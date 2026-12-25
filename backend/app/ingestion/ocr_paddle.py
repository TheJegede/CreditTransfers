"""PaddleOCR PP-StructureV3 table recognition (primary OCR stage)."""
from pathlib import Path

from app.ingestion.schemas import CanonicalCourseRow

_LOW_CONFIDENCE_THRESHOLD = 0.70
_LOW_CONFIDENCE_FRACTION = 0.30


def _reconstruct_rows(ocr_result: list, img_height: int) -> list[list[tuple[str, float]]]:
    """Group OCR words into rows by vertical bbox position."""
    words: list[tuple[int, str, float]] = []  # (y_center, text, conf)
    for line in ocr_result:
        if not line:
            continue
        bbox, (text, conf) = line
        # bbox is [[x1,y1],[x2,y1],[x2,y2],[x1,y2]]
        y_center = int((bbox[0][1] + bbox[2][1]) / 2)
        words.append((y_center, text, conf))

    if not words:
        return []

    words.sort(key=lambda w: w[0])
    row_tolerance = img_height * 0.015  # 1.5% of page height

    rows: list[list[tuple[str, float]]] = []
    current_row: list[tuple[str, float]] = []
    current_y = words[0][0]

    for y, text, conf in words:
        if abs(y - current_y) > row_tolerance:
            if current_row:
                rows.append(current_row)
            current_row = [(text, conf)]
            current_y = y
        else:
            current_row.append((text, conf))

    if current_row:
        rows.append(current_row)

    return rows


def _rows_to_courses(rows: list[list[tuple[str, float]]]) -> list[CanonicalCourseRow]:
    """Heuristically map word rows to CanonicalCourseRow objects."""
    import re

    course_code_re = re.compile(r"^[A-Z]{2,6}[\s\-]?\d{2,4}[A-Z]?$")
    grade_values = {
        "A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-",
        "D+", "D", "D-", "F", "WF", "W", "P", "NP",
    }
    credit_re = re.compile(r"^\d+(\.\d)?$")

    courses: list[CanonicalCourseRow] = []

    for row in rows:
        texts = [t for t, _ in row]
        confs = [c for _, c in row]
        combined = " ".join(texts)

        course_code = None
        grade = None
        credits_raw = None
        title_parts = []

        for text in texts:
            text_upper = text.strip().upper()
            if course_code_re.match(text_upper):
                course_code = text.strip()
            elif text_upper in grade_values:
                grade = text_upper
            elif credit_re.match(text.strip()):
                val = float(text.strip())
                if 0.5 <= val <= 20:
                    credits_raw = val
            else:
                title_parts.append(text)

        title = " ".join(title_parts).strip() or None

        if not course_code and not title:
            continue

        avg_conf = sum(confs) / len(confs) if confs else 0.0
        confidences = {
            "course_code": avg_conf if course_code else 0.0,
            "title": avg_conf if title else 0.0,
            "credits_raw": avg_conf if credits_raw else 0.0,
            "grade": avg_conf if grade else 0.0,
        }
        confidences = {k: v for k, v in confidences.items() if v > 0}

        anomaly_flags: list[str] = []
        if not course_code:
            anomaly_flags.append("missing_course_code")
        if credits_raw is None:
            anomaly_flags.append("missing_credits")

        courses.append(CanonicalCourseRow(
            course_code=course_code,
            title=title,
            credits_raw=credits_raw,
            grade=grade,
            field_confidences=confidences,
            source="ocr_paddle",
            anomaly_flags=anomaly_flags,
        ))

    return courses


def needs_tesseract_fallback(courses: list[CanonicalCourseRow]) -> bool:
    """Return True if >30% of cells have confidence <0.70."""
    if not courses:
        return True
    low_count = 0
    total = 0
    for c in courses:
        for conf in c.field_confidences.values():
            total += 1
            if conf < _LOW_CONFIDENCE_THRESHOLD:
                low_count += 1
    if total == 0:
        return True
    return (low_count / total) > _LOW_CONFIDENCE_FRACTION


def parse(file_path: Path) -> list[CanonicalCourseRow]:
    """Run PaddleOCR on a scanned PDF. Raises ImportError if paddleocr not installed."""
    try:
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise ImportError(
            "PaddleOCR not installed. Run: pip install paddlepaddle paddleocr"
        ) from exc

    try:
        from pdf2image import convert_from_path
    except ImportError as exc:
        raise ImportError(
            "pdf2image not installed. Run: pip install pdf2image"
        ) from exc

    ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    images = convert_from_path(str(file_path), dpi=200)
    all_courses: list[CanonicalCourseRow] = []

    for img in images:
        import numpy as np

        img_array = np.array(img)
        img_height = img_array.shape[0]
        result = ocr.ocr(img_array, cls=True)
        if result and result[0]:
            rows = _reconstruct_rows(result[0], img_height)
            all_courses.extend(_rows_to_courses(rows))

    return all_courses
