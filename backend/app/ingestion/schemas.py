from enum import Enum
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, model_validator


class DocType(str, Enum):
    pesc_xml = "pesc_xml"
    born_digital_pdf = "born_digital_pdf"
    scanned_pdf = "scanned_pdf"


class ConfidenceTier(str, Enum):
    pass_ok = "pass"
    soft_flag = "soft_flag"
    human_review = "human_review"


def confidence_tier(score: float) -> ConfidenceTier:
    if score >= 0.95:
        return ConfidenceTier.pass_ok
    if score >= 0.85:
        return ConfidenceTier.soft_flag
    return ConfidenceTier.human_review


GRADE_TO_GPA: dict[str, float] = {
    "A+": 4.0,
    "A": 4.0,
    "A-": 3.7,
    "B+": 3.3,
    "B": 3.0,
    "B-": 2.7,
    "C+": 2.3,
    "C": 2.0,
    "C-": 1.7,
    "D+": 1.3,
    "D": 1.0,
    "D-": 0.7,
    "F": 0.0,
    "WF": 0.0,
    "E": 0.0,
}

CREDIT_MULTIPLIERS = {
    "semester": 1.0,
    "quarter": 2 / 3,
    "ects": 0.5,
    "cats": 0.25,
    "unknown": 1.0,
}


def normalize_grade(grade: str | None) -> float | None:
    if grade is None:
        return None
    return GRADE_TO_GPA.get(grade.strip().upper())


def normalize_credits(credits: float | None, system: str) -> float | None:
    if credits is None:
        return None
    return round(credits * CREDIT_MULTIPLIERS.get(system, 1.0), 2)


class CanonicalCourseRow(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    transcript_id: UUID | None = None
    sending_institution_id: UUID | None = None
    course_code: str | None = None
    title: str | None = None
    description: str | None = None
    credits_raw: float | None = None
    credits_normalized: float | None = None
    credit_system: str = "semester"
    grade: str | None = None
    grade_normalized: float | None = None
    term: str | None = None
    term_year: int | None = None
    course_level: str = "unknown"
    field_confidences: dict[str, float] = Field(default_factory=dict)
    source: str = "manual"
    bbox: dict[str, Any] | None = None
    human_corrected_fields: list[str] = Field(default_factory=list)
    anomaly_flags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def fit_database_columns(self) -> "CanonicalCourseRow":
        """Cut or drop values the database would reject, so one bad row cannot fail an upload."""
        for field, limit in (("course_code", 20), ("title", 200), ("grade", 10), ("term", 50)):
            value = getattr(self, field)
            if value and len(value) > limit:
                setattr(self, field, value[:limit])
                self.anomaly_flags.append(f"{field}_cut_short")
                self.field_confidences[field] = 0.0
        if self.credits_raw is not None and not 0 <= self.credits_raw <= 999:
            self.credits_raw = None
            self.anomaly_flags.append("credits_out_of_range")
            self.field_confidences.pop("credits_raw", None)
        return self

    @model_validator(mode="after")
    def derive_normalized_fields(self) -> "CanonicalCourseRow":
        if self.grade_normalized is None and self.grade:
            self.grade_normalized = normalize_grade(self.grade)
        if self.credits_normalized is None and self.credits_raw is not None:
            self.credits_normalized = normalize_credits(self.credits_raw, self.credit_system)
        return self

    def overall_confidence(self) -> float:
        if not self.field_confidences:
            return 0.0
        return sum(self.field_confidences.values()) / len(self.field_confidences)


class ResolvedInstitution(BaseModel):
    unit_id: str | None = None
    name: str
    state: str | None = None
    institution_type: str | None = None
    match_score: float = 0.0


class HumanReviewEvent(BaseModel):
    course_row_id: UUID
    field: str
    confidence: float
    value: str | None
    reason: str


class IngestionResult(BaseModel):
    transcript_id: UUID | None = None
    doc_type: DocType
    institution: ResolvedInstitution | None = None
    courses: list[CanonicalCourseRow] = Field(default_factory=list)
    human_review_events: list[HumanReviewEvent] = Field(default_factory=list)
    parse_errors: list[str] = Field(default_factory=list)

    def needs_review(self) -> bool:
        """True if anything failed or a field is below the human-review threshold.

        Scans always need review: OCR can skip a line without any sign that it did.
        """
        return (
            bool(self.parse_errors)
            or self.doc_type == DocType.scanned_pdf
            or any(
                confidence_tier(event.confidence) == ConfidenceTier.human_review
                for event in self.human_review_events
            )
        )


class TranscriptUploadResponse(BaseModel):
    transcript_id: UUID
    status: str
    message: str


class CourseCorrection(BaseModel):
    """Evaluator edits. Limits match the courses_sending columns."""

    course_code: str | None = Field(None, max_length=20)
    title: str | None = Field(None, max_length=200)
    credits_raw: float | None = Field(None, ge=0, le=999)
    credit_system: Literal["semester", "quarter", "ects", "cats", "unknown"] | None = None
    grade: str | None = Field(None, max_length=10)
    term: str | None = Field(None, max_length=50)
    term_year: int | None = Field(None, ge=1900, le=2100)
    course_level: Literal["100", "200", "300", "400", "graduate", "unknown"] | None = None
    description: str | None = None
