"""Turn lines of transcript text into course rows. Shared by the PDF and OCR parsers."""

import re
from collections.abc import Iterable

from app.ingestion.schemas import CanonicalCourseRow

GRADES = {
    *("A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "F"),
    *("WF", "W", "P", "NP", "S", "U", "I", "IP", "CR", "NC", "TR"),
}
_NOT_A_SUBJECT = {
    *("FALL", "SPRING", "SUMMER", "WINTER", "AUTUMN", "TERM", "YEAR", "PAGE", "GPA", "BOX", "ID"),
    *("TOTAL", "SUITE", "ROOM", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUNE", "JUL", "JULY"),
    *("AUG", "SEP", "SEPT", "OCT", "NOV", "DEC"),
}
_CODE = r"[A-Z]{2,6}[ -]?\d{1,4}[A-Z]{0,2}"
_CODE_RE = re.compile(rf"^{_CODE}$")
_CODE_IN_LINE_RE = re.compile(rf"(?<!\S)({_CODE})(?![\w.])[\s:.-]*")
_NUMBER_RE = re.compile(r"^\d{1,3}(\.\d{1,3})?$")
_SEASON = r"(Fall|Spring|Summer|Winter|Autumn)"
_TERM_RE = re.compile(
    rf"\b(?:{_SEASON}(?:\s+(?:Semester|Quarter|Term|Session))?,?\s+(\d{{4}})"
    rf"|(\d{{4}})\s+{_SEASON}(?:\s+(?:Semester|Quarter|Term|Session))?)\b",
    re.IGNORECASE,
)
_QUARTER_RE = re.compile(r"\bquarter\s+(hours|units|credits)|\b" + _SEASON + r"\s+quarter\b", re.I)
_SUMMARY_RE = re.compile(r"\b(total|cumulative|gpa|credits? earned|hours earned)\b", re.I)
_INSTITUTION_RE = re.compile(
    r"\b(University|College|Institute|Polytechnic|Academy|Seminary|Conservatory)\b", re.I
)


def find_term(text: str) -> tuple[str | None, int | None]:
    """'Fall Semester 2023' or '2023 Fall' -> ('Fall', 2023)."""
    match = _TERM_RE.search(text or "")
    if not match:
        return None, None
    return (match[1] or match[4]).capitalize(), int(match[2] or match[3])


def uses_quarters(text: str) -> bool:
    return bool(_QUARTER_RE.search(text))


def find_institution(lines: Iterable[str]) -> str | None:
    """First line near the top of the page that names a college or university."""
    for line in list(lines)[:15]:
        name = re.split(r"\b(?:official|unofficial|academic)?\s*transcript\b", line, flags=re.I)[0]
        name = name.strip(" -–|:,")
        if _INSTITUTION_RE.search(name) and 2 <= len(name.split()) <= 12:
            return name
    return None


def make_course(
    source: str,
    base_confidence: float,
    course_code: str | None,
    title: str | None,
    credits_raw: float | None,
    grade: str | None,
    term: str | None = None,
    term_year: int | None = None,
    credit_system: str = "semester",
) -> CanonicalCourseRow:
    """Build a row. Values in an unexpected format get at most 0.80; missing ones get none."""
    well_formed = {
        "course_code": bool(course_code and _CODE_RE.match(course_code)),
        "title": bool(title and re.search(r"[A-Za-z]{2}", title)),
        "credits_raw": credits_raw is not None and 0 <= credits_raw <= 20,
        "grade": bool(grade and grade.upper() in GRADES),
    }
    values = {
        "course_code": course_code,
        "title": title,
        "credits_raw": credits_raw,
        "grade": grade,
    }
    flags = []
    if not course_code:
        flags.append("missing_course_code")
    if credits_raw is None:
        flags.append("missing_credits")
    return CanonicalCourseRow(
        course_code=course_code,
        title=title,
        credits_raw=credits_raw,
        credit_system=credit_system,
        grade=grade,
        term=term,
        term_year=term_year,
        field_confidences={
            field: round(base_confidence if well_formed[field] else min(base_confidence, 0.80), 3)
            for field, value in values.items()
            if value is not None
        },
        source=source,
        anomaly_flags=flags,
    )


def _split_title(text: str) -> tuple[str, float | None, str | None]:
    """'Calculus I 4.0 B+ 13.2' -> ('Calculus I', 4.0, 'B+')."""
    tokens = text.split()
    start = len(tokens)
    while start and (_NUMBER_RE.match(tokens[start - 1]) or tokens[start - 1] in GRADES):
        start -= 1
    tail = tokens[start:]
    # The same credits twice, once without the decimal point ("40 4.0"): drop the misread one
    for i, (first, second) in enumerate(zip(tail, tail[1:], strict=False)):
        if re.fullmatch(r"[1-9]0", first) and second == f"{first[0]}.0":
            del tokens[start + i]
            tail = tokens[start:]
            break
    # A leading 'I', or a whole number just before the credits, belongs to the title
    while tail and (tail[0] == "I" or re.match(r"\d+ \d+\.\d|\d [1-9]0\b", " ".join(tail[:2]))):
        start, tail = start + 1, tail[1:]
    credits_raw = next((float(t) for t in tail if _NUMBER_RE.match(t)), None)
    grade = next((t for t in tail if t in GRADES), None)
    return " ".join(tokens[:start]).strip(" .-:=~—"), credits_raw, grade


def courses_from_lines(lines: list[tuple[str, float]], source: str) -> list[CanonicalCourseRow]:
    """Read course rows from (text, confidence) lines, in page order.

    In OCR text, a line that starts with a course code is kept even when its credits and grade
    are unreadable, so that a person sees it.
    """
    is_ocr = source.startswith("ocr_")
    credit_system = "quarter" if any(uses_quarters(text) for text, _ in lines) else "semester"
    courses: list[CanonicalCourseRow] = []
    term, term_year = None, None

    for raw, confidence in lines:
        text = " ".join(re.sub(r"[|\[\]{}_]+", " ", raw).split())
        line_term, line_year = find_term(text)
        body = _TERM_RE.sub(" ", text) if line_term else text

        codes = [
            m
            for m in _CODE_IN_LINE_RE.finditer(body)
            if re.match(r"[A-Z]+", m[1])[0] not in _NOT_A_SUBJECT
        ]
        # Two-column pages put two courses on one line; split only if every part is complete
        starts = [m.start() for m in codes] + [len(body)]
        parts = [(m[1], *_split_title(body[m.end() : end])) for m, end in zip(codes, starts[1:])]
        columns = len(parts) > 1 and all(t and c is not None for _, t, c, _ in parts)
        if codes and not columns:
            parts = [(codes[0][1], *_split_title(body[codes[0].end() :]))]
        starts_with_code = bool(codes) and len(body[: codes[0].start()].strip()) <= 2
        parts = [
            p for p in parts if p[1] and (p[2] is not None or p[3] or (is_ocr and starts_with_code))
        ]

        if not parts and not _SUMMARY_RE.search(body):
            # Credits and a grade but no readable code: keep the row for a person to check
            title, credits_raw, grade = _split_title(body)
            if credits_raw is not None and grade and re.search(r"[A-Za-z]{3}", title):
                parts = [(None, title, credits_raw, grade)]

        if not parts:
            if line_term:
                term, term_year = line_term, line_year
            continue

        for code, title, credits_raw, grade in parts:
            if is_ocr:
                title = re.sub(r"^[b-z] ", "", title)  # a speck read as a letter
            row_term = (line_term, line_year) if line_term else (term, term_year)
            if columns:
                row_term = (None, None)  # a heading may belong to either column
            lost_point = is_ocr and credits_raw is not None and 20 < credits_raw < 100
            if lost_point:
                credits_raw /= 10  # "4.0" read as "40"
            course = make_course(
                source, confidence, code, title, credits_raw, grade, *row_term, credit_system
            )
            if lost_point:
                course.anomaly_flags.append("credits_decimal_restored")
                course.field_confidences["credits_raw"] = min(confidence, 0.80)
            courses.append(course)
    return courses
