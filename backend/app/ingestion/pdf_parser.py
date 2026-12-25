"""Born-digital PDF parser using pdfplumber."""

from pathlib import Path

import pdfplumber

from app.ingestion.row_parser import (
    courses_from_lines,
    find_institution,
    find_term,
    make_course,
    uses_quarters,
)
from app.ingestion.schemas import CanonicalCourseRow

# The text layer is exact; what can go wrong is putting a value in the wrong field
_TEXT_CONFIDENCE = 0.97

# Checked in order, so "Course Title" is a title and "Semester Hours" is credits
_HEADER_KEYWORDS = {
    "title": ("title", "description", "name"),
    "credits_raw": ("credit", "unit", "hr", "hours"),
    "grade": ("grade", "mark"),
    "course_number": ("number", "num", "no.", "catalog"),
    "course_code": ("course", "subj", "dept", "prefix", "crse", "code"),
    "term": ("term", "semester", "quarter", "period"),
}


def _classify_columns(headers: list[str | None]) -> dict[str, int]:
    """Map field names to column indices from the header text."""
    mapping: dict[str, int] = {}
    for i, header in enumerate(headers):
        text = (header or "").lower().replace("\n", " ").strip()
        for field, keywords in _HEADER_KEYWORDS.items():
            if any(k in text for k in keywords):
                mapping.setdefault(field, i)
                break
    if "course_code" not in mapping and "course_number" in mapping:
        mapping["course_code"] = mapping.pop("course_number")
    return mapping


def _courses_from_table(
    table: list[list[str | None]], credit_system: str
) -> list[CanonicalCourseRow]:
    columns = _classify_columns(table[0])
    if (
        not {"course_code", "title"} <= columns.keys()
        or not {"credits_raw", "grade"} & columns.keys()
    ):
        return []

    courses = []
    for row in table[1:]:
        cells = {
            field: " ".join((row[i] or "").split()) or None
            for field, i in columns.items()
            if i < len(row)
        }
        code = (
            " ".join(filter(None, (cells.get("course_code"), cells.get("course_number")))) or None
        )
        if not code and not cells.get("title"):
            continue
        try:
            credits_raw = float(cells.get("credits_raw") or "")
        except ValueError:
            credits_raw = None
        if credits_raw is None and not cells.get("grade"):
            continue  # a heading such as "Fall 2023" that spans the table
        term, term_year = find_term(cells.get("term") or "")
        courses.append(
            make_course(
                "born_digital_pdf",
                _TEXT_CONFIDENCE,
                code,
                cells.get("title"),
                credits_raw,
                cells.get("grade"),
                term or cells.get("term"),
                term_year,
                credit_system,
            )
        )
    return courses


def parse(file_path: Path) -> tuple[list[CanonicalCourseRow], str | None]:
    """Parse born-digital PDF. Returns (course_rows, institution_name)."""
    with pdfplumber.open(file_path) as pdf:
        pages = [
            ((page.extract_text() or "").splitlines(), page.extract_tables()) for page in pdf.pages
        ]

    lines = [(line, _TEXT_CONFIDENCE) for page_lines, _ in pages for line in page_lines]
    credit_system = "quarter" if any(uses_quarters(line) for line, _ in lines) else "semester"
    from_tables = [
        course
        for _, tables in pages
        for table in tables
        if len(table) > 1
        for course in _courses_from_table(table, credit_system)
    ]
    from_lines = courses_from_lines(lines, "born_digital_pdf")

    # Tables without ruled lines are often missed or only partly found
    courses = from_tables if len(from_tables) >= len(from_lines) else from_lines
    return courses, find_institution(pages[0][0]) if pages else None
