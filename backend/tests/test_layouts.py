"""Course rows read from generated PDFs, scans and text lines, compared with what was put in."""

import json
import shutil
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

from app.ingestion import ocr_tesseract, ocr_vision
from app.ingestion.pipeline import _run_ocr_cascade, process
from app.ingestion.row_parser import courses_from_lines, find_institution, find_term

COURSES = [
    ("CS 101", "Introduction to Computer Science", 3.0, "A", "Fall", 2023),
    ("MATH 151", "Calculus I", 4.0, "B+", "Fall", 2023),
    ("PHYS 2A", "Physics 2", 4.0, "C", "Spring", 2024),
    ("BIOL-240", "Anatomy, Human", 4.0, "W", "Spring", 2024),
]
GRID = [("GRID", (0, 0), (-1, -1), 0.5, "black")]
HAS_OCR = bool(
    (shutil.which("tesseract") or Path(ocr_tesseract._WINDOWS_PATH).exists())
    and shutil.which("pdftoppm")
)
needs_ocr = pytest.mark.skipif(not HAS_OCR, reason="needs Tesseract and Poppler")


def make_pdf(path: Path, layout: str) -> Path:
    styles = getSampleStyleSheet()
    flow = [
        Paragraph("Miami Dade College", styles["Title"]),
        Paragraph(
            "Student Name: Jane Quillfeather ID: 004512367 DOB: 01/02/2001", styles["Normal"]
        ),
        Spacer(1, 10),
    ]
    if layout in ("ruled", "plain"):
        header = ("Course No.", "Course Title", "Semester Hours", "Final Grade", "Term")
        rows = [(c, t, str(k), g, f"{s} {y}") for c, t, k, g, s, y in COURSES]
        flow.append(Table([header, *rows], style=GRID if layout == "ruled" else []))
    elif layout == "terms":
        for season, year in (("Fall", 2023), ("Spring", 2024)):
            flow.append(Paragraph(f"{season} Semester {year}", styles["Heading3"]))
            rows = [
                (c, t, str(k), str(k), g, "12.0") for c, t, k, g, s, _ in COURSES if s == season
            ]
            flow.append(Table(rows))
    flow += [
        Spacer(1, 10),
        Paragraph("Total Credits Earned 15.0 GPA 3.10", styles["Normal"]),
        Paragraph("Printed for Jane Quillfeather", styles["Normal"]),
    ]
    SimpleDocTemplate(str(path), pagesize=letter).build(flow)
    return path


def make_scan(path: Path, layout: str) -> Path:
    from pdf2image import convert_from_path

    page = convert_from_path(str(make_pdf(path.with_name("source.pdf"), layout)), dpi=200)[0]
    page.convert("L").save(path.with_suffix(".png"))
    c = canvas.Canvas(str(path), pagesize=letter)
    c.drawImage(str(path.with_suffix(".png")), 0, 0, *letter)
    c.save()
    return path


def as_tuples(courses):
    return [(c.course_code, c.title, c.credits_raw, c.grade, c.term, c.term_year) for c in courses]


@pytest.mark.parametrize("layout", ["ruled", "plain", "terms"])
def test_digital_pdf(tmp_path, layout):
    result = process(make_pdf(tmp_path / "t.pdf", layout))
    assert result.doc_type.value == "born_digital_pdf"
    assert as_tuples(result.courses) == COURSES
    assert result.institution.unit_id == "135717"
    assert not result.needs_review()


@needs_ocr
@pytest.mark.parametrize("layout", ["ruled", "terms"])
def test_scanned_pdf(tmp_path, layout):
    result = process(make_scan(tmp_path / "t.pdf", layout))
    assert result.doc_type.value == "scanned_pdf"
    assert as_tuples(result.courses) == COURSES
    assert result.institution.unit_id == "135717"
    assert result.needs_review()  # always, for scans


# ── Lines of text ─────────────────────────────────────────────────────────────


def read(*lines, source="born_digital_pdf"):
    return courses_from_lines([(line, 0.97) for line in lines], source)


def test_term_heading_applies_to_the_rows_below():
    courses = read("2023 Fall", "CS 101 Intro 3.0 A", "Spring Quarter 2024", "CS 102 Next 3.0 B")
    assert [(c.term, c.term_year) for c in courses] == [("Fall", 2023), ("Spring", 2024)]


@pytest.mark.parametrize(
    "line",
    [
        "Total Credits Earned 25.0 GPA 3.10",
        "Printed for Jane Doe on May 1 2024",
        "PO BOX 1200 Miami FL",
        "SUITE 100 Main Street 3.0",
    ],
)
def test_other_lines_are_not_courses(line):
    assert read(line) == []


def test_two_courses_on_one_line_are_split():
    courses = read("CS 101 Intro to Computing 3.0 A PHYS 201 Mechanics 4.0 B")
    assert [(c.course_code, c.credits_raw, c.grade) for c in courses] == [
        ("CS 101", 3.0, "A"),
        ("PHYS 201", 4.0, "B"),
    ]


def test_course_code_in_a_title_does_not_split_the_row():
    (course,) = read("CS 201 Follows CS 101 3.0 A")
    assert (course.course_code, course.title) == ("CS 201", "Follows CS 101")


def test_unreadable_values_keep_the_row_for_review():
    (course,) = read("MATH 151 Calcuust OB", source="ocr_tesseract")
    assert course.credits_raw is None
    assert "missing_credits" in course.anomaly_flags


def test_lost_decimal_point_is_restored_and_flagged():
    (course,) = read("CHEM 110 General Chemistry 40 A", source="ocr_tesseract")
    assert course.credits_raw == 4.0
    assert "credits_decimal_restored" in course.anomaly_flags


@pytest.mark.parametrize(
    "line", ["MATH 151 Calculus I 40 4.0 B+ 12.0", "MATH 151 s Calculus I 4.0 4.0 B+ 12.0"]
)
def test_ocr_noise_stays_out_of_the_title(line):
    (course,) = read(line, source="ocr_tesseract")
    assert (course.title, course.credits_raw, course.grade) == ("Calculus I", 4.0, "B+")


def test_quarter_credits_are_converted():
    (course,) = read("All credits are quarter hours", "CS 101 Intro 4.5 A")[-1:]
    assert (course.credit_system, course.credits_normalized) == ("quarter", 3.0)


def test_institution_and_term_helpers():
    assert find_institution(["OFFICIAL ACADEMIC TRANSCRIPT", "Ohio University - Transcript"]) == (
        "Ohio University"
    )
    assert find_institution(["OFFICIAL ACADEMIC TRANSCRIPT"]) is None
    assert find_term("no term here") == (None, None)


# ── PESC ──────────────────────────────────────────────────────────────────────


def test_pesc_school_in_header_quarter_units_and_no_term(tmp_path):
    path = tmp_path / "t.xml"
    path.write_text("""
        <a:CollegeTranscript xmlns:a="urn:org:pesc:message:CollegeTranscript:v1.2.0">
          <TransmissionData><Source><Organization>
            <OrganizationName>Miami Dade College</OrganizationName>
          </Organization></Source></TransmissionData>
          <Student><AcademicRecord>
            <AcademicSession>
              <AcademicSessionDetail><SessionDesignator>2022-09</SessionDesignator>
              </AcademicSessionDetail>
              <Course><CourseCreditUnits>Quarter</CourseCreditUnits>
                <CourseCreditValue>4.5</CourseCreditValue>
                <OriginalCourseID>CS-1</OriginalCourseID><CourseTitle>Intro</CourseTitle></Course>
            </AcademicSession>
            <Course><CourseTitle>Transferred</CourseTitle></Course>
          </AcademicRecord></Student>
        </a:CollegeTranscript>""")
    result = process(path)
    first, second = result.courses
    assert result.institution.unit_id == "135717"
    assert (first.course_code, first.term, first.term_year) == ("CS-1", "Fall", 2022)
    assert (first.credit_system, first.credits_normalized) == ("quarter", 3.0)
    assert second.anomaly_flags == ["missing_course_code", "missing_credits"]


def test_pesc_does_not_read_local_files(tmp_path):
    (tmp_path / "secret.txt").write_text("TOPSECRET")
    path = tmp_path / "t.xml"
    path.write_text(
        f'<!DOCTYPE x [<!ENTITY e SYSTEM "{(tmp_path / "secret.txt").as_uri()}">]>'
        "<CollegeTranscript><Student><AcademicRecord><Course><CourseTitle>&e;</CourseTitle>"
        "</Course></AcademicRecord></Student></CollegeTranscript>"
    )
    assert "TOPSECRET" not in process(path).model_dump_json()


# ── OCR order and privacy ─────────────────────────────────────────────────────


def test_a_failing_ocr_stage_falls_through_to_the_next():
    good = read(*(f"CS {n} Title here 3.0 A" for n in (101, 102)), source="ocr_tesseract")
    with (
        patch("app.ingestion.ocr_paddle.parse", side_effect=RuntimeError("broken")),
        patch("app.ingestion.ocr_tesseract.parse", return_value=(good, "Ohio University")),
    ):
        assert _run_ocr_cascade(Path("x.pdf")) == (good, "Ohio University", [])


def test_uncertain_rows_are_kept_when_every_stage_fails():
    weak = courses_from_lines([("CS 101 Intro 3.0 A", 0.4)], "ocr_tesseract")
    with (
        patch("app.ingestion.ocr_paddle.parse", side_effect=ImportError("not installed")),
        patch("app.ingestion.ocr_tesseract.parse", return_value=(weak, None)),
        patch("app.ingestion.ocr_vision.parse", side_effect=RuntimeError("no key")),
    ):
        courses, _, problems = _run_ocr_cascade(Path("x.pdf"))
    assert courses == weak
    assert len(problems) == 3


@needs_ocr
@pytest.mark.parametrize("layout", ["ruled", "terms"])
def test_personal_details_are_removed_before_a_page_is_sent(tmp_path, layout):
    from pdf2image import convert_from_path

    page = convert_from_path(str(make_scan(tmp_path / "t.pdf", layout)), dpi=200)[0]
    sent = " ".join(line["text"] for line in ocr_tesseract.read_lines(ocr_vision.redact_page(page)))
    for private in ("Jane", "Quillfeather", "004512367", "2001"):
        assert private not in sent
    assert "Calculus" in sent and "PHYS" in sent


@needs_ocr
def test_page_without_a_course_table_is_never_sent(tmp_path):
    scan = make_scan(tmp_path / "t.pdf", "no table")
    client = MagicMock()
    with (
        patch("anthropic.Anthropic", return_value=client),
        patch.object(ocr_vision.settings, "anthropic_api_key", "test"),
        pytest.raises(RuntimeError, match="personal details"),
    ):
        ocr_vision.parse(scan)
    client.messages.create.assert_not_called()


@needs_ocr
def test_vision_reply_becomes_courses(tmp_path):
    scan = make_scan(tmp_path / "t.pdf", "ruled")
    reply = json.dumps(
        [{"course_code": "CS 101", "title": "Intro", "credits_raw": 3, "grade": "A"}]
    )
    client = MagicMock()
    client.messages.create.return_value.content = [MagicMock(text=f"```json\n{reply}\n```")]
    with (
        patch("anthropic.Anthropic", return_value=client),
        patch.object(ocr_vision.settings, "anthropic_api_key", "test"),
    ):
        courses, _ = ocr_vision.parse(scan)
    assert [(c.course_code, c.credits_raw, c.source) for c in courses] == [
        ("CS 101", 3.0, "llm_vision")
    ]


def test_paddle_boxes_are_joined_into_lines():
    from app.ingestion.ocr_paddle import _group_lines

    def box(x, y):
        return [(x, y), (x + 50, y), (x + 50, y + 20), (x, y + 20)]

    result = {
        "rec_texts": ["3.0 A", "CS 101", "Intro", "Next line"],
        "rec_scores": [0.9, 0.9, 0.9, 0.5],
        "rec_polys": [box(300, 103), box(10, 100), box(100, 98), box(10, 140)],
    }
    assert [text for text, _ in _group_lines(result)] == ["CS 101 Intro 3.0 A", "Next line"]
