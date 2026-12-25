"""PESC College Transcript v1.8 XML parser."""
from pathlib import Path

from lxml import etree

from app.ingestion.schemas import CanonicalCourseRow

_CREDIT_UNIT_MAP = {
    "semesterhours": "semester",
    "quarterhours": "quarter",
    "ects": "ects",
}


def _ns(tag: str, ns: str) -> str:
    return f"{{{ns}}}{tag}" if ns else tag


def _text(element, local_name: str, ns: str) -> str | None:
    el = element.find(_ns(local_name, ns))
    return el.text.strip() if el is not None and el.text else None


def _findall(element, local_name: str, ns: str) -> list:
    return element.findall(_ns(local_name, ns))


def _detect_ns(root: etree._Element) -> str:
    tag = root.tag
    return tag[1:].split("}")[0] if tag.startswith("{") else ""


def _parse_credit_units(el) -> tuple[float | None, str]:
    if el is None or el.text is None:
        return None, "semester"
    try:
        value = float(el.text.strip())
    except ValueError:
        return None, "semester"
    units_attr = (el.get("units") or "SemesterHours").lower().replace(" ", "")
    credit_system = _CREDIT_UNIT_MAP.get(units_attr, "semester")
    return value, credit_system


def parse(file_path: Path) -> tuple[list[CanonicalCourseRow], str | None]:
    """Parse PESC XML. Returns (course_rows, institution_name)."""
    tree = etree.parse(str(file_path))
    root = tree.getroot()
    ns = _detect_ns(root)

    # Structure: CollegeTranscript > AcademicRecord > AcademicRecordBatch > School
    academic_record = root.find(_ns("AcademicRecord", ns))
    if academic_record is None:
        return [], None

    # Institution name
    institution_name: str | None = None
    batch = academic_record.find(_ns("AcademicRecordBatch", ns))
    if batch is not None:
        school = batch.find(_ns("School", ns))
        if school is not None:
            institution_name = _text(school, "OrganizationName", ns)

    courses: list[CanonicalCourseRow] = []

    for session in _findall(academic_record, "AcademicSession", ns):
        term: str | None = None
        term_year: int | None = None
        credit_system_default = "semester"

        detail = session.find(_ns("AcademicSessionDetail", ns))
        if detail is not None:
            session_type = _text(detail, "SessionType", ns) or ""
            session_year = _text(detail, "SessionYear", ns)
            term = session_type or None
            if session_year:
                try:
                    term_year = int(session_year)
                except ValueError:
                    pass
            if "quarter" in session_type.lower():
                credit_system_default = "quarter"

        for course_el in _findall(session, "Course", ns):
            course_code = _text(course_el, "CourseNumber", ns)
            title = _text(course_el, "CourseTitle", ns)
            grade = _text(course_el, "AcademicGrade", ns)

            attempted_el = course_el.find(_ns("AttemptedCredits", ns))
            credits_raw, credit_system = _parse_credit_units(attempted_el)
            if credit_system == "semester" and credit_system_default != "semester":
                credit_system = credit_system_default

            confidences: dict[str, float] = {}
            if course_code:
                confidences["course_code"] = 1.0
            if title:
                confidences["title"] = 1.0
            if credits_raw is not None:
                confidences["credits_raw"] = 1.0
            if grade:
                confidences["grade"] = 1.0

            anomaly_flags: list[str] = []
            if not course_code:
                anomaly_flags.append("missing_course_code")
            if credits_raw is None:
                anomaly_flags.append("missing_credits")

            courses.append(CanonicalCourseRow(
                course_code=course_code,
                title=title,
                credits_raw=credits_raw,
                credit_system=credit_system,
                grade=grade,
                term=term,
                term_year=term_year,
                field_confidences=confidences,
                source="pesc_xml",
                anomaly_flags=anomaly_flags,
            ))

    return courses, institution_name
