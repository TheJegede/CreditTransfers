"""Tesseract 5 fallback OCR stage."""
from pathlib import Path

from app.ingestion.schemas import CanonicalCourseRow

_LOW_CONFIDENCE_THRESHOLD = 0.75


def needs_vision_fallback(courses: list[CanonicalCourseRow]) -> bool:
    """Return True if overall average confidence < 0.75."""
    if not courses:
        return True
    total_conf = 0.0
    count = 0
    for c in courses:
        for v in c.field_confidences.values():
            total_conf += v
            count += 1
    if count == 0:
        return True
    return (total_conf / count) < _LOW_CONFIDENCE_THRESHOLD


def parse(file_path: Path) -> list[CanonicalCourseRow]:
    """Run Tesseract on a scanned PDF. Raises ImportError if pytesseract not installed."""
    try:
        import pytesseract
    except ImportError as exc:
        raise ImportError("pytesseract not installed. Run: pip install pytesseract") from exc

    try:
        from pdf2image import convert_from_path
    except ImportError as exc:
        raise ImportError("pdf2image not installed. Run: pip install pdf2image") from exc

    import re

    import pandas as pd

    course_code_re = re.compile(r"^[A-Z]{2,6}[\s\-]?\d{2,4}[A-Z]?$")
    grade_values = {
        "A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-",
        "D+", "D", "D-", "F", "WF", "W", "P", "NP",
    }
    credit_re = re.compile(r"^\d+(\.\d)?$")

    images = convert_from_path(str(file_path), dpi=300)
    all_courses: list[CanonicalCourseRow] = []

    for img in images:
        data = pytesseract.image_to_data(
            img, config="--psm 6", output_type=pytesseract.Output.DATAFRAME
        )
        data = data[data["conf"] > 0].copy()
        data["conf_norm"] = data["conf"] / 100.0

        # Group words into lines by (block_num, par_num, line_num)
        lines = (
            data.groupby(["block_num", "par_num", "line_num"])
            .apply(lambda g: (
                " ".join(g["text"].tolist()),
                float(g["conf_norm"].mean()),
            ))
            .tolist()
        )

        for line_text, line_conf in lines:
            words = line_text.split()
            course_code = None
            grade = None
            credits_raw = None
            title_parts = []

            for word in words:
                word_up = word.strip().upper()
                if course_code_re.match(word_up):
                    course_code = word.strip()
                elif word_up in grade_values:
                    grade = word_up
                elif credit_re.match(word.strip()):
                    val = float(word.strip())
                    if 0.5 <= val <= 20:
                        credits_raw = val
                else:
                    title_parts.append(word)

            title = " ".join(title_parts).strip() or None
            if not course_code and not title:
                continue

            confidences = {}
            if course_code:
                confidences["course_code"] = line_conf
            if title:
                confidences["title"] = line_conf
            if credits_raw is not None:
                confidences["credits_raw"] = line_conf
            if grade:
                confidences["grade"] = line_conf

            anomaly_flags: list[str] = []
            if not course_code:
                anomaly_flags.append("missing_course_code")
            if credits_raw is None:
                anomaly_flags.append("missing_credits")

            all_courses.append(CanonicalCourseRow(
                course_code=course_code,
                title=title,
                credits_raw=credits_raw,
                grade=grade,
                field_confidences=confidences,
                source="ocr_tesseract",
                anomaly_flags=anomaly_flags,
            ))

    return all_courses
