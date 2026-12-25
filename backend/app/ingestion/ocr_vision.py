"""Claude Vision LLM fallback — third-stage OCR for low-confidence pages."""
import base64
import json
import re
from pathlib import Path

from app.core.config import settings
from app.ingestion.schemas import CanonicalCourseRow

_PII_PATTERNS = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # SSN
    re.compile(r"\b[A-Z][a-z]+,\s+[A-Z][a-z]+\b"),  # "Last, First" name pattern
    re.compile(r"\b\d{7,10}\b"),  # student ID numbers
]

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


def _strip_pii(text: str) -> str:
    for pattern in _PII_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


def _image_to_b64(img_path: Path) -> str:
    with open(img_path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode()


def _parse_llm_response(content: str) -> list[dict]:
    content = content.strip()
    # Strip markdown code fences if present
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\n?", "", content)
        content = re.sub(r"\n?```$", "", content)
    return json.loads(content)


def parse_image(img_path: Path) -> list[CanonicalCourseRow]:
    """Extract courses from a single page image via Claude Vision API."""
    import anthropic

    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set — vision fallback unavailable")

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    img_b64 = _image_to_b64(img_path)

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

        courses.append(CanonicalCourseRow(
            course_code=course_code,
            title=title,
            credits_raw=credits_raw,
            grade=grade,
            term=term,
            term_year=term_year,
            field_confidences=confidences,
            source="llm_vision",
            anomaly_flags=anomaly_flags,
        ))

    return courses


def parse(file_path: Path) -> list[CanonicalCourseRow]:
    """Run Claude Vision on all pages of a scanned PDF."""
    try:
        from pdf2image import convert_from_path
    except ImportError as exc:
        raise ImportError("pdf2image not installed. Run: pip install pdf2image") from exc

    import tempfile

    from PIL import Image

    images = convert_from_path(str(file_path), dpi=200)
    all_courses: list[CanonicalCourseRow] = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        for i, img in enumerate(images):
            img_path = Path(tmp_dir) / f"page_{i:03d}.png"
            img.save(img_path, "PNG")
            try:
                page_courses = parse_image(img_path)
                all_courses.extend(page_courses)
            except Exception:
                continue

    return all_courses
