"""PaddleOCR stage (primary OCR when installed: pip install paddlepaddle paddleocr)."""

from functools import lru_cache
from pathlib import Path

from app.ingestion.row_parser import courses_from_lines, find_institution
from app.ingestion.schemas import CanonicalCourseRow

_LOW_CONFIDENCE_THRESHOLD = 0.70
_LOW_CONFIDENCE_FRACTION = 0.30


def _group_lines(result: dict) -> list[tuple[str, float]]:
    """Join the text boxes of one page into (text, confidence) lines, left to right."""
    boxes = []
    for text, score, polygon in zip(result["rec_texts"], result["rec_scores"], result["rec_polys"]):
        xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
        boxes.append(((min(ys) + max(ys)) / 2, min(xs), max(ys) - min(ys), text, float(score)))
    boxes.sort()

    lines: list[list[tuple]] = []
    for box in boxes:
        if lines and box[0] - lines[-1][0][0] < box[2] / 2:  # within half a text height
            lines[-1].append(box)
        else:
            lines.append([box])
    joined = []
    for line in lines:
        line.sort(key=lambda box: box[1])
        joined.append((" ".join(b[3] for b in line), sum(b[4] for b in line) / len(line)))
    return joined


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


@lru_cache(maxsize=1)
def _get_ocr():
    from paddleocr import PaddleOCR

    return PaddleOCR(lang="en", use_doc_orientation_classify=False, use_doc_unwarping=False)


def parse(file_path: Path) -> tuple[list[CanonicalCourseRow], str | None]:
    """Run PaddleOCR 3 on a scanned PDF. Returns (course_rows, institution_name)."""
    ocr = _get_ocr()

    import numpy as np
    from pdf2image import convert_from_path

    lines = [
        line
        for image in convert_from_path(str(file_path), dpi=200)
        for result in ocr.predict(np.array(image))
        for line in _group_lines(result)
    ]
    return courses_from_lines(lines, "ocr_paddle"), find_institution(t for t, _ in lines)
