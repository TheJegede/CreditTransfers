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
                events.append(HumanReviewEvent(
                    course_row_id=course.id,
                    field=field,
                    confidence=conf,
                    value=str(value) if value is not None else None,
                    reason=reason,
                ))
    return events


def _run_ocr_cascade(file_path: Path) -> tuple[list[CanonicalCourseRow], list[str]]:
    """Run PaddleOCR → Tesseract → Vision LLM fallback chain."""
    errors: list[str] = []

    try:
        from app.ingestion import ocr_paddle
        courses = ocr_paddle.parse(file_path)
        if not ocr_paddle.needs_tesseract_fallback(courses):
            logger.info("PaddleOCR succeeded with %d courses", len(courses))
            return courses, errors
        logger.info("PaddleOCR low confidence — falling back to Tesseract")
    except ImportError as e:
        errors.append(f"PaddleOCR unavailable: {e}")
        logger.warning("PaddleOCR import failed: %s", e)
        courses = []

    try:
        from app.ingestion import ocr_tesseract
        courses = ocr_tesseract.parse(file_path)
        if not ocr_tesseract.needs_vision_fallback(courses):
            logger.info("Tesseract succeeded with %d courses", len(courses))
            return courses, errors
        logger.info("Tesseract low confidence — falling back to Vision LLM")
    except ImportError as e:
        errors.append(f"Tesseract unavailable: {e}")
        logger.warning("Tesseract import failed: %s", e)
        courses = []

    try:
        from app.ingestion import ocr_vision
        courses = ocr_vision.parse(file_path)
        logger.info("Vision LLM fallback produced %d courses", len(courses))
        return courses, errors
    except Exception as e:
        errors.append(f"Vision LLM fallback failed: {e}")
        logger.error("All OCR stages failed: %s", e)

    return [], errors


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
            cascade_courses, ocr_errors = _run_ocr_cascade(file_path)
            courses = cascade_courses
            parse_errors.extend(ocr_errors)

    except Exception as e:
        parse_errors.append(f"Parse failed ({doc_type}): {e}")
        logger.exception("Parse failed for %s", file_path)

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
