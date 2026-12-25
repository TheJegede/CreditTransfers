"""Tesseract 5 OCR stage, used when PaddleOCR is not installed or not confident."""

import re
import shutil
from pathlib import Path

from app.core.config import settings
from app.ingestion.row_parser import courses_from_lines, find_institution
from app.ingestion.schemas import CanonicalCourseRow

_LOW_CONFIDENCE_THRESHOLD = 0.75
_WINDOWS_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def needs_vision_fallback(courses: list[CanonicalCourseRow]) -> bool:
    """Return True if overall average confidence < 0.75."""
    confidences = [v for c in courses for v in c.field_confidences.values()]
    return not confidences or sum(confidences) / len(confidences) < _LOW_CONFIDENCE_THRESHOLD


def _long_runs(dark, length: int):
    """Mark dark pixels that are part of a horizontal run of at least `length`."""
    import numpy as np

    padded = np.pad(dark.astype(np.int32), ((0, 0), (1, 0))).cumsum(axis=1)
    full = (padded[:, length:] - padded[:, :-length]) == length  # run starts here
    marks = np.zeros((dark.shape[0], dark.shape[1] + 1), dtype=np.int32)
    marks[:, : full.shape[1]] += full
    marks[:, length : length + full.shape[1]] -= full
    return marks.cumsum(axis=1)[:, :-1] > 0


def remove_ruled_lines(image):
    """Erase table gridlines, which Tesseract reads as letters and brackets."""
    import numpy as np
    from PIL import Image, ImageFilter

    pixels = np.array(image.convert("L"))
    dark = pixels < 200
    length = max(40, pixels.shape[1] // 25)  # longer than any letter stroke
    lines = _long_runs(dark, length) | _long_runs(dark.T, length).T
    # widen by 3 pixels to take the soft edges of the lines too
    lines = np.array(Image.fromarray(lines).convert("L").filter(ImageFilter.MaxFilter(7))) > 0
    pixels[lines] = 255
    return Image.fromarray(pixels)


def read_lines(image) -> list[dict]:
    """OCR one page image. Each line: text, conf (0-1), top, bottom, words with boxes."""
    import pytesseract

    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    elif not shutil.which("tesseract") and Path(_WINDOWS_PATH).exists():
        pytesseract.pytesseract.tesseract_cmd = _WINDOWS_PATH

    data = pytesseract.image_to_data(
        remove_ruled_lines(image), config="--psm 6", output_type=pytesseract.Output.DICT
    )
    lines: dict[tuple, list[dict]] = {}
    for i, text in enumerate(data["text"]):
        confidence = float(data["conf"][i])
        if confidence < 0 or not text.strip():
            continue
        if set(text) == {"|"}:  # gridlines are gone, so this is a Roman numeral: "Calculus |"
            text = "I" * len(text)
        elif re.fullmatch(r"([CFPSUW])\1+", text, re.IGNORECASE) and not text.isupper():
            text = text[0].upper()  # a lone "C" is often read as "Cc", "W" as "WwW"
        elif re.fullmatch(r"[BCD]t", text):
            text = text[0] + "+"
        text = re.sub(r",(?=[A-Za-z])", ", ", text)
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        left, top = data["left"][i], data["top"][i]
        box = (left, top, left + data["width"][i], top + data["height"][i])
        lines.setdefault(key, []).append({"text": text, "conf": confidence / 100, "box": box})
    return [
        {
            "text": " ".join(w["text"] for w in words),
            "conf": sum(w["conf"] for w in words) / len(words),
            "top": min(w["box"][1] for w in words),
            "bottom": max(w["box"][3] for w in words),
            "words": words,
        }
        for words in lines.values()
    ]


def parse(file_path: Path) -> tuple[list[CanonicalCourseRow], str | None]:
    """Run Tesseract on a scanned PDF. Returns (course_rows, institution_name)."""
    from pdf2image import convert_from_path

    lines = [
        (line["text"], line["conf"])
        for image in convert_from_path(str(file_path), dpi=300, grayscale=True)
        for line in read_lines(image)
    ]
    return courses_from_lines(lines, "ocr_tesseract"), find_institution(t for t, _ in lines)
