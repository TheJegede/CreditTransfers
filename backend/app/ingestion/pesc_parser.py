"""PESC College Transcript XML parser.

Reads the element names of the PESC standard (CourseCreditValue, CourseAcademicGrade, ...).
Names are matched without their namespace, which changes with every version.
"""

import re
from pathlib import Path

from lxml import etree

from app.ingestion.row_parser import find_term
from app.ingestion.schemas import CanonicalCourseRow

# CourseCreditUnits values; anything else (clock hours, CEUs, ...) has no fixed conversion
_CREDIT_UNITS = {"semester": "semester", "quarter": "quarter"}
_SEASON_BY_MONTH = {
    **dict.fromkeys((1, 2, 3, 4), "Spring"),
    **dict.fromkeys((5, 6, 7), "Summer"),
    **dict.fromkeys((8, 9, 10, 11, 12), "Fall"),
}


def _text(element, path: str) -> str | None:
    """Text at a path of local names, e.g. 'School/OrganizationName'."""
    xpath = "./" + "/".join(f"*[local-name()='{name}']" for name in path.split("/"))
    found = element.xpath(xpath)
    return (found[0].text or "").strip() or None if found else None


def _session_term(session) -> tuple[str | None, int | None]:
    detail = "AcademicSessionDetail/"
    name = _text(session, detail + "SessionName")
    term, year = find_term(name or "")
    if term:
        return term, year
    # SessionDesignator is YYYY-MM, the month the session starts
    date = _text(session, detail + "SessionDesignator") or _text(
        session, detail + "SessionBeginDate"
    )
    match = re.match(r"(\d{4})-(\d{2})", date or "")
    if match:
        return name or _SEASON_BY_MONTH.get(int(match[2])), int(match[1])
    return name, None


def _course_code(course) -> str | None:
    subject, number = _text(course, "CourseSubjectAbbreviation"), _text(course, "CourseNumber")
    if subject and number:
        return f"{subject} {number}"
    return number or _text(course, "OriginalCourseID") or _text(course, "AgencyCourseID")


def parse(file_path: Path) -> tuple[list[CanonicalCourseRow], str | None]:
    """Parse PESC XML. Returns (course_rows, institution_name)."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    root = etree.parse(str(file_path), parser).getroot()
    if etree.QName(root).localname != "CollegeTranscript":
        raise ValueError(
            f"Not a PESC College Transcript: root element is '{etree.QName(root).localname}'"
        )

    record = "./*[local-name()='Student']/*[local-name()='AcademicRecord']"
    institution_name = next(
        filter(None, (_text(r, "School/OrganizationName") for r in root.xpath(record))), None
    ) or _text(root, "TransmissionData/Source/Organization/OrganizationName")

    courses: list[CanonicalCourseRow] = []
    # Courses sit in a session, or directly in the record when they have no term
    for course in root.xpath(
        f"{record}/*[local-name()='AcademicSession']/*[local-name()='Course']"
        f" | {record}/*[local-name()='Course']"
    ):
        parent = course.getparent()
        term, term_year = (
            _session_term(parent)
            if etree.QName(parent).localname == "AcademicSession"
            else (None, None)
        )
        code, title = _course_code(course), _text(course, "CourseTitle")
        grade = _text(course, "CourseAcademicGrade")
        try:
            credits_raw = float(_text(course, "CourseCreditValue") or "")
        except ValueError:
            credits_raw = None
        units = (_text(course, "CourseCreditUnits") or "Semester").lower()

        flags = []
        if not code:
            flags.append("missing_course_code")
        if credits_raw is None:
            flags.append("missing_credits")
        if units not in _CREDIT_UNITS:
            flags.append("unknown_credit_units")

        values = {"course_code": code, "title": title, "credits_raw": credits_raw, "grade": grade}
        courses.append(
            CanonicalCourseRow(
                **values,
                credit_system=_CREDIT_UNITS.get(units, "unknown"),
                term=term,
                term_year=term_year,
                field_confidences={k: 1.0 for k, v in values.items() if v is not None},
                source="pesc_xml",
                anomaly_flags=flags,
            )
        )
    return courses, institution_name
