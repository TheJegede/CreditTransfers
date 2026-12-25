"""Main ingestion pipeline — orchestrates classifier → parser → resolver → validation."""

import logging
import uuid
from pathlib import Path

from app.ingestion import classifier, institution_resolver
from app.ingestion.schemas import (
    CanonicalCourseRow,
    ConfidenceTier,
    DocType,
    HumanReviewEvent,
    IngestionResult,
    confidence_tier,
)

logger = logging.getLogger(__name__)

_CONFIDENCE_FIELDS = ("course_code", "title", "credits_raw", "grade")


def _flag_courses(courses: list[CanonicalCourseRow]) -> list[HumanReviewEvent]:
    events: list[HumanReviewEvent] = []
    for course in courses:
        for field in _CONFIDENCE_FIELDS:
            conf = course.field_confidences.get(field, 0.0)
            tier = confidence_tier(conf)
            if tier != ConfidenceTier.pass_ok:
                value = getattr(course, field, None)
                reason = (
                    f"Confidence {conf:.2f} below pass threshold (0.95)"
                    if tier == ConfidenceTier.soft_flag
                    else f"Confidence {conf:.2f} requires human review"
                )
                events.append(
                    HumanReviewEvent(
                        course_row_id=course.id,
                        field=field,
                        confidence=conf,
                        value=str(value) if value is not None else None,
                        reason=reason,
                    )
                )
    return events


def _run_ocr_cascade(file_path: Path) -> tuple[list[CanonicalCourseRow], str | None, list[str]]:
    """Run PaddleOCR → Tesseract → Vision LLM until one is confident.

    Returns (courses, institution_name, problems). When no stage is confident, returns the
    last rows found together with what went wrong, so a person can finish the job.
    """
    from app.ingestion import ocr_paddle, ocr_tesseract, ocr_vision

    stages = [
        ("PaddleOCR", ocr_paddle.parse, ocr_paddle.needs_tesseract_fallback),
        ("Tesseract", ocr_tesseract.parse, ocr_tesseract.needs_vision_fallback),
        ("Vision LLM", ocr_vision.parse, lambda courses: not courses),
    ]
    courses: list[CanonicalCourseRow] = []
    institution_name: str | None = None
    problems: list[str] = []
    for name, parse, needs_next_stage in stages:
        try:
            found, found_name = parse(file_path)
        except Exception as e:
            problems.append(f"{name} unavailable: {e}")
            logger.warning("%s failed: %s", name, e)
            continue
        courses = found or courses
        institution_name = institution_name or found_name
        if not needs_next_stage(found):
            logger.info("%s succeeded with %d courses", name, len(found))
            return courses, institution_name, []
        problems.append(f"{name}: low confidence")
    return courses, institution_name, problems


def process(
    file_path: Path,
    transcript_id: uuid.UUID | None = None,
) -> IngestionResult:
    """Full ingestion pipeline. Returns IngestionResult with canonical course rows."""
    parse_errors: list[str] = []

    # Stage 1: classify
    try:
        doc_type_str = classifier.classify(file_path)
        doc_type = DocType(doc_type_str)
    except Exception as e:
        parse_errors.append(f"Classification failed: {e}")
        doc_type = DocType.born_digital_pdf

    courses: list[CanonicalCourseRow] = []
    institution_name: str | None = None

    # Stage 2: parse
    try:
        if doc_type == DocType.pesc_xml:
            from app.ingestion import pesc_parser

            courses, institution_name = pesc_parser.parse(file_path)

        elif doc_type == DocType.born_digital_pdf:
            from app.ingestion import pdf_parser

            courses, institution_name = pdf_parser.parse(file_path)

        else:  # scanned_pdf
            courses, institution_name, ocr_errors = _run_ocr_cascade(file_path)
            parse_errors.extend(ocr_errors)

    except Exception as e:
        parse_errors.append(f"Parse failed ({doc_type}): {e}")
        logger.exception("Parse failed for %s", file_path)

    if not courses and not parse_errors:
        parse_errors.append("No courses found in the document")

    # Stage 3: assign transcript_id
    for course in courses:
        course.transcript_id = transcript_id

    # Stage 4: resolve institution
    resolved_institution = None
    if institution_name:
        try:
            resolved_institution = institution_resolver.resolve(institution_name)
        except Exception as e:
            parse_errors.append(f"Institution resolver failed: {e}")

    # Stage 5: flag low-confidence fields
    review_events = _flag_courses(courses)

    return IngestionResult(
        transcript_id=transcript_id,
        doc_type=doc_type,
        institution=resolved_institution,
        courses=courses,
        human_review_events=review_events,
        parse_errors=parse_errors,
    )
