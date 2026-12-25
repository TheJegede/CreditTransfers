"""Claude Vision LLM fallback — third-stage OCR for low-confidence pages.

Only the course table is sent; see redact_page.
"""

import base64
import io
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw

from app.core.config import settings
from app.ingestion.ocr_tesseract import read_lines
from app.ingestion.row_parser import courses_from_lines
from app.ingestion.schemas import CanonicalCourseRow

_ID_NUMBER_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b|\b\d{7,10}\b|\S+@\S+")
_PERSON_LINE_RE = re.compile(
    r"\b(student|name|ssn|social security|dob|birth|address|phone|e-?mail)\b|\bID\b", re.IGNORECASE
)
_TABLE_HEADER_RE = re.compile(
    r"(?=.*\b(course|subject)\b)(?=.*\b(credits?|units|hours|grade)\b)", re.I
)

_EXTRACTION_PROMPT = """You are a transcript parser. Extract the course list from this university transcript image.

Return ONLY a JSON array. Each element must have these fields (use null if not present):
- course_code: string (e.g. "CS 101")
- title: string (e.g. "Introduction to Computer Science")
- credits_raw: number (e.g. 3.0)
- grade: string (e.g. "A", "B+")
- term: string (e.g. "Fall", "Spring", "Quarter 1")
- term_year: integer (e.g. 2023)

Example: [{"course_code": "MATH 151", "title": "Calculus I", "credits_raw": 4.0, "grade": "A", "term": "Fall", "term_year": 2023}]

Return ONLY the JSON array, no other text."""


def redact_page(image: Image.Image) -> Image.Image | None:
    """Return the part of the page from the course table down, with personal details blacked out.

    Returns None when the table cannot be located: the page must then not leave this machine.
    """
    lines = read_lines(image)
    table_top = next(
        (
            line["top"]
            for line in sorted(lines, key=lambda line: line["top"])
            if _TABLE_HEADER_RE.search(line["text"])
            or any(c.course_code for c in courses_from_lines([(line["text"], 1.0)], "llm_vision"))
        ),
        None,
    )
    if table_top is None:
        return None

    # Words from "Student: Jane Smith" lines are hidden wherever they appear again
    personal_words = {
        word["text"].strip(",.:;").lower()
        for line in lines
        if line["bottom"] <= table_top and _PERSON_LINE_RE.search(line["text"])
        for word in line["words"]
        if word["text"][:1].isupper() and len(word["text"]) > 2
    }
    page = image.convert("RGB")
    draw = ImageDraw.Draw(page)
    for line in lines:
        if line["bottom"] <= table_top:
            continue
        is_course = bool(courses_from_lines([(line["text"], 1.0)], "llm_vision"))
        is_personal = _PERSON_LINE_RE.search(line["text"]) and not is_course
        is_header = _TABLE_HEADER_RE.search(line["text"])
        for word in line["words"]:
            if (is_personal and not is_header) or (
                _ID_NUMBER_RE.search(word["text"])
                or (not is_course and word["text"].strip(",.:;").lower() in personal_words)
            ):
                draw.rectangle(word["box"], fill="black")
    return page.crop((0, max(0, table_top - 5), page.width, page.height))


def _parse_llm_response(content: str) -> list[dict]:
    content = content.strip()
    # Strip markdown code fences if present
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\n?", "", content)
        content = re.sub(r"\n?```$", "", content)
    return json.loads(content)


def parse_image(image: Image.Image) -> list[CanonicalCourseRow]:
    """Extract courses from one redacted page image via Claude Vision API."""
    import anthropic

    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set — vision fallback unavailable")

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    img_b64 = base64.standard_b64encode(buffer.getvalue()).decode()

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=2048,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": img_b64,
                        },
                    },
                    {"type": "text", "text": _EXTRACTION_PROMPT},
                ],
            }
        ],
    )

    raw = message.content[0].text
    rows = _parse_llm_response(raw)
    courses: list[CanonicalCourseRow] = []

    for row in rows:
        if not isinstance(row, dict):
            continue
        credits_val = row.get("credits_raw")
        credits_raw: float | None = None
        if credits_val is not None:
            try:
                credits_raw = float(credits_val)
            except (TypeError, ValueError):
                pass

        term_year_val = row.get("term_year")
        term_year: int | None = None
        if term_year_val is not None:
            try:
                term_year = int(term_year_val)
            except (TypeError, ValueError):
                pass

        course_code = row.get("course_code")
        title = row.get("title")
        grade = row.get("grade")
        term = row.get("term")

        confidences = {}
        if course_code:
            confidences["course_code"] = 0.85
        if title:
            confidences["title"] = 0.85
        if credits_raw is not None:
            confidences["credits_raw"] = 0.85
        if grade:
            confidences["grade"] = 0.85

        anomaly_flags: list[str] = []
        if not course_code:
            anomaly_flags.append("missing_course_code")
        if credits_raw is None:
            anomaly_flags.append("missing_credits")

        courses.append(
            CanonicalCourseRow(
                course_code=course_code,
                title=title,
                credits_raw=credits_raw,
                grade=grade,
                term=term,
                term_year=term_year,
                field_confidences=confidences,
                source="llm_vision",
                anomaly_flags=anomaly_flags,
            )
        )

    return courses


def parse(file_path: Path) -> tuple[list[CanonicalCourseRow], str | None]:
    """Run Claude Vision on all pages of a scanned PDF.

    The institution name is cut off with the page header, so it is never returned here.
    """
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set — vision fallback unavailable")

    from pdf2image import convert_from_path

    pages = [redact_page(image) for image in convert_from_path(str(file_path), dpi=200)]
    if not any(pages):
        raise RuntimeError("Course table not found, so personal details could not be removed")
    return [course for page in pages if page for course in parse_image(page)], None
