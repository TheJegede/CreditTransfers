"""Phase 1 ingestion tests — PESC parser, classifier, institution resolver, schemas."""
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"
SAMPLE_PESC = FIXTURES_DIR / "sample_pesc.xml"


# ── Schemas ────────────────────────────────────────────────────────────────────

class TestCanonicalCourseRow:
    def test_grade_normalization(self):
        from app.ingestion.schemas import CanonicalCourseRow

        row = CanonicalCourseRow(grade="A", source="pesc_xml")
        assert row.grade_normalized == 4.0

    def test_grade_normalization_bplus(self):
        from app.ingestion.schemas import CanonicalCourseRow

        row = CanonicalCourseRow(grade="B+", source="pesc_xml")
        assert row.grade_normalized == 3.3

    def test_credit_normalization_quarter(self):
        from app.ingestion.schemas import CanonicalCourseRow

        row = CanonicalCourseRow(credits_raw=6.0, credit_system="quarter", source="pesc_xml")
        assert row.credits_normalized == pytest.approx(4.0, abs=0.01)

    def test_credit_normalization_ects(self):
        from app.ingestion.schemas import CanonicalCourseRow

        row = CanonicalCourseRow(credits_raw=6.0, credit_system="ects", source="pesc_xml")
        assert row.credits_normalized == pytest.approx(3.0, abs=0.01)

    def test_overall_confidence(self):
        from app.ingestion.schemas import CanonicalCourseRow

        row = CanonicalCourseRow(
            source="pesc_xml",
            field_confidences={"course_code": 1.0, "title": 1.0, "credits_raw": 0.5},
        )
        assert row.overall_confidence() == pytest.approx(5 / 6, abs=0.01)

    def test_unknown_grade_returns_none(self):
        from app.ingestion.schemas import CanonicalCourseRow

        row = CanonicalCourseRow(grade="AUDIT", source="pesc_xml")
        assert row.grade_normalized is None


class TestConfidenceTier:
    def test_pass_tier(self):
        from app.ingestion.schemas import ConfidenceTier, confidence_tier

        assert confidence_tier(0.97) == ConfidenceTier.pass_ok
        assert confidence_tier(1.0) == ConfidenceTier.pass_ok

    def test_soft_flag_tier(self):
        from app.ingestion.schemas import ConfidenceTier, confidence_tier

        assert confidence_tier(0.90) == ConfidenceTier.soft_flag
        assert confidence_tier(0.85) == ConfidenceTier.soft_flag

    def test_human_review_tier(self):
        from app.ingestion.schemas import ConfidenceTier, confidence_tier

        assert confidence_tier(0.70) == ConfidenceTier.human_review
        assert confidence_tier(0.0) == ConfidenceTier.human_review


# ── Classifier ────────────────────────────────────────────────────────────────

class TestClassifier:
    def test_xml_extension(self, tmp_path):
        from app.ingestion.classifier import classify

        f = tmp_path / "transcript.xml"
        f.write_text("<root/>")
        assert classify(f) == "pesc_xml"

    def test_unsupported_extension(self, tmp_path):
        from app.ingestion.classifier import classify

        f = tmp_path / "transcript.doc"
        f.write_bytes(b"dummy")
        with pytest.raises(ValueError, match="Unsupported"):
            classify(f)

    def _make_mock_pdf(self, pages_text: list[str]):
        mock_pages = []
        for text in pages_text:
            p = MagicMock()
            p.extract_text.return_value = text
            mock_pages.append(p)
        mock_pdf = MagicMock()
        mock_pdf.pages = mock_pages
        mock_pdf.__enter__ = lambda s: mock_pdf
        mock_pdf.__exit__ = MagicMock(return_value=False)
        return mock_pdf

    def test_pdf_born_digital(self, tmp_path):
        from app.ingestion.classifier import classify

        f = tmp_path / "transcript.pdf"
        f.write_bytes(b"dummy")

        mock_pdfplumber = MagicMock()
        mock_pdfplumber.open.return_value = self._make_mock_pdf(["A" * 500, "B" * 500])

        with patch.dict("sys.modules", {"pdfplumber": mock_pdfplumber}):
            # Re-import to pick up mock
            import importlib
            import app.ingestion.classifier as cls_mod
            importlib.reload(cls_mod)
            assert cls_mod.classify(f) == "born_digital_pdf"

    def test_pdf_scanned(self, tmp_path):
        from app.ingestion.classifier import classify

        f = tmp_path / "scan.pdf"
        f.write_bytes(b"dummy")

        mock_pdfplumber = MagicMock()
        mock_pdfplumber.open.return_value = self._make_mock_pdf([""])

        with patch.dict("sys.modules", {"pdfplumber": mock_pdfplumber}):
            import importlib
            import app.ingestion.classifier as cls_mod
            importlib.reload(cls_mod)
            assert cls_mod.classify(f) == "scanned_pdf"


# ── PESC Parser ───────────────────────────────────────────────────────────────

class TestPescParser:
    def test_parses_course_count(self):
        from app.ingestion.pesc_parser import parse

        courses, institution = parse(SAMPLE_PESC)
        assert len(courses) == 5

    def test_institution_name(self):
        from app.ingestion.pesc_parser import parse

        _, institution = parse(SAMPLE_PESC)
        assert institution == "Riverside Community College"

    def test_first_course_fields(self):
        from app.ingestion.pesc_parser import parse

        courses, _ = parse(SAMPLE_PESC)
        cs101 = courses[0]
        assert cs101.course_code == "CS101"
        assert cs101.title == "Introduction to Computer Science"
        assert cs101.credits_raw == 3.0
        assert cs101.grade == "A"
        assert cs101.credit_system == "semester"

    def test_grade_b_plus(self):
        from app.ingestion.pesc_parser import parse

        courses, _ = parse(SAMPLE_PESC)
        math = courses[1]
        assert math.grade == "B+"
        assert math.grade_normalized == 3.3

    def test_source_is_pesc_xml(self):
        from app.ingestion.pesc_parser import parse

        courses, _ = parse(SAMPLE_PESC)
        assert all(c.source == "pesc_xml" for c in courses)

    def test_all_confidences_are_1(self):
        from app.ingestion.pesc_parser import parse

        courses, _ = parse(SAMPLE_PESC)
        for course in courses:
            for field, conf in course.field_confidences.items():
                assert conf == 1.0, f"Expected 1.0 for {field}, got {conf}"

    def test_term_and_year_extracted(self):
        from app.ingestion.pesc_parser import parse

        courses, _ = parse(SAMPLE_PESC)
        assert courses[0].term == "Fall"
        assert courses[0].term_year == 2023
        assert courses[3].term == "Spring"
        assert courses[3].term_year == 2024

    def test_credit_normalization_applied(self):
        from app.ingestion.pesc_parser import parse

        courses, _ = parse(SAMPLE_PESC)
        # Semester credits → credits_normalized == credits_raw
        assert courses[0].credits_normalized == 3.0


# ── Institution Resolver ──────────────────────────────────────────────────────

class TestInstitutionResolver:
    pytestmark = pytest.mark.skipif(
        __import__("importlib.util", fromlist=["find_spec"]).find_spec("rapidfuzz") is None,
        reason="rapidfuzz not installed",
    )
    def test_exact_name_match(self):
        from app.ingestion.institution_resolver import resolve

        result = resolve("Riverside Community College")
        assert result.match_score >= 0.90
        assert result.unit_id == "100001"

    def test_fuzzy_match(self):
        from app.ingestion.institution_resolver import resolve

        result = resolve("Riverside Comm College", state="CA")
        assert result.match_score >= 0.70

    def test_state_filter(self):
        from app.ingestion.institution_resolver import resolve

        result = resolve("University of California Berkeley", state="CA")
        assert result.state == "CA"

    def test_no_match_returns_stub(self):
        from app.ingestion.institution_resolver import resolve

        result = resolve("Zzzz University of Nowhere Important", state="ZZ")
        assert result.name is not None  # returns something

    def test_accreditation_flag(self):
        from app.ingestion.institution_resolver import resolve

        result = resolve("Riverside Community College")
        assert result.accredited is True


# ── Pipeline ──────────────────────────────────────────────────────────────────

class TestPipeline:
    def test_pesc_end_to_end(self):
        from app.ingestion.pipeline import process

        result = process(SAMPLE_PESC)
        assert result.doc_type.value == "pesc_xml"
        assert len(result.courses) == 5
        assert result.institution is not None
        assert result.institution.name is not None

    def test_human_review_events_generated(self):
        from app.ingestion.pipeline import process

        result = process(SAMPLE_PESC)
        # PESC confidence is 1.0 → no review events
        assert len(result.human_review_events) == 0

    def test_low_confidence_generates_review_events(self):
        from app.ingestion.pipeline import _flag_courses
        from app.ingestion.schemas import CanonicalCourseRow

        course = CanonicalCourseRow(
            source="ocr_paddle",
            course_code="CS101",
            title="Intro CS",
            credits_raw=3.0,
            grade="B",
            field_confidences={"course_code": 0.60, "title": 0.60, "credits_raw": 0.60, "grade": 0.60},
        )
        events = _flag_courses([course])
        assert len(events) == 4
        assert all(e.confidence == 0.60 for e in events)

    def test_parse_errors_on_bad_file(self, tmp_path):
        from app.ingestion.pipeline import process

        bad = tmp_path / "bad.xml"
        bad.write_text("not xml at all <<<")
        result = process(bad)
        assert len(result.parse_errors) > 0
