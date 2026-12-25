"""Born-digital PDF parser using pdfplumber."""
import re
from pathlib import Path

import pdfplumber

from app.ingestion.schemas import CanonicalCourseRow

_COURSE_CODE_RE = re.compile(r"^[A-Z]{2,6}[\s\-]?\d{2,4}[A-Z]?$")
_CREDIT_RE = re.compile(r"^\d+(\.\d)?$")
_GRADE_VALUES = {
    "A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-",
    "D+", "D", "D-", "F", "WF", "W", "P", "NP", "S", "U", "I", "IP",
}


def _classify_columns(headers: list[str]) -> dict[str, int]:
    """Map semantic column names to indices by fuzzy header matching."""
    mapping: dict[str, int] = {}
    for i, h in enumerate(headers):
        h_lower = (h or "").lower().strip()
        if any(k in h_lower for k in ("course", "subj", "dept", "prefix", "num", "crse")):
            mapping.setdefault("course_code", i)
        elif any(k in h_lower for k in ("title", "description", "name")):
            mapping.setdefault("title", i)
        elif any(k in h_lower for k in ("credit", "unit", "hr", "hours")):
            mapping.setdefault("credits_raw", i)
        elif any(k in h_lower for k in ("grade", "mark", "final")):
            mapping.setdefault("grade", i)
        elif any(k in h_lower for k in ("term", "semester", "quarter", "period")):
            mapping.setdefault("term", i)
    return mapping


def _infer_columns_heuristic(row: list[str | None]) -> dict[str, int]:
    """Fallback: infer columns from cell values when no header is present."""
    mapping: dict[str, int] = {}
    for i, cell in enumerate(row):
        val = (cell or "").strip()
        if not val:
            continue
        if _COURSE_CODE_RE.match(val):
            mapping.setdefault("course_code", i)
        elif val.upper() in _GRADE_VALUES:
            mapping.setdefault("grade", i)
        elif _CREDIT_RE.match(val) and float(val) <= 20:
            mapping.setdefault("credits_raw", i)
    return mapping


def _cell_confidence(value: str | None) -> float:
    return 0.90 if (value and value.strip()) else 0.30


def _extract_institution_from_text(first_page_text: str) -> str | None:
    lines = [ln.strip() for ln in first_page_text.splitlines() if ln.strip()]
    for line in lines[:10]:
        if len(line) > 8 and not any(c.isdigit() for c in line[:4]):
            return line
    return None


def parse(file_path: Path) -> tuple[list[CanonicalCourseRow], str | None]:
    """Parse born-digital PDF. Returns (course_rows, institution_name)."""
    courses: list[CanonicalCourseRow] = []
    institution_name: str | None = None

    with pdfplumber.open(file_path) as pdf:
        for page_idx, page in enumerate(pdf.pages):
            if page_idx == 0:
                text = page.extract_text() or ""
                institution_name = _extract_institution_from_text(text)

            tables = page.extract_tables()
            for table in tables:
                if not table or len(table) < 2:
                    continue

                header_row = table[0]
                col_map = _classify_columns([str(c) for c in header_row])
                data_start = 1

                if not col_map:
                    # No recognizable header — try first data row heuristic
                    col_map = _infer_columns_heuristic([str(c) for c in header_row])
                    data_start = 0

                for row in table[data_start:]:
                    if not row or all(not c for c in row):
                        continue

                    def get(key: str) -> str | None:
                        idx = col_map.get(key)
                        if idx is None or idx >= len(row):
                            return None
                        return (str(row[idx]) or "").strip() or None

                    course_code = get("course_code")
                    title = get("title")
                    grade = get("grade")
                    term = get("term")
                    credits_str = get("credits_raw")

                    credits_raw: float | None = None
                    if credits_str:
                        try:
                            credits_raw = float(credits_str)
                        except ValueError:
                            pass

                    # Skip rows that look like blank separators
                    if not course_code and not title:
                        continue

                    # Guess credit system from context
                    credit_system = "semester"
                    if term and "quarter" in term.lower():
                        credit_system = "quarter"

                    confidences = {
                        "course_code": _cell_confidence(course_code),
                        "title": _cell_confidence(title),
                        "credits_raw": _cell_confidence(credits_str),
                        "grade": _cell_confidence(grade),
                    }

                    anomaly_flags: list[str] = []
                    if not course_code:
                        anomaly_flags.append("missing_course_code")
                    if credits_raw is None:
                        anomaly_flags.append("missing_credits")

                    row_obj = CanonicalCourseRow(
                        course_code=course_code,
                        title=title,
                        credits_raw=credits_raw,
                        credit_system=credit_system,
                        grade=grade,
                        term=term,
                        field_confidences=confidences,
                        source="born_digital_pdf",
                        anomaly_flags=anomaly_flags,
                    )
                    courses.append(row_obj)

    return courses, institution_name
