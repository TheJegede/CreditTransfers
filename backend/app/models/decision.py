import enum
import uuid
from datetime import datetime

from sqlalchemy import ARRAY, Boolean, DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DecisionClass(str, enum.Enum):
    direct_equivalent = "direct_equivalent"
    subject_elective = "subject_elective"
    gen_ed = "gen_ed"
    generic_elective = "generic_elective"
    denied = "denied"
    pending = "pending"


class ConfidenceTier(str, enum.Enum):
    auto_approve = "auto_approve"
    evaluator_queue = "evaluator_queue"
    faculty_queue = "faculty_queue"
    manual = "manual"


class StageMatched(str, enum.Enum):
    articulation_table = "articulation_table"
    vector_retrieval = "vector_retrieval"
    cross_encoder = "cross_encoder"
    llm_judge = "llm_judge"


class OverrideReasonCode(str, enum.Enum):
    topic_mismatch = "topic_mismatch"
    credit_mismatch = "credit_mismatch"
    level_mismatch = "level_mismatch"
    rigor_insufficient = "rigor_insufficient"
    prerequisite_gap = "prerequisite_gap"
    department_policy = "department_policy"
    age_limit = "age_limit"
    other = "other"


class Decision(Base):
    """Decision record — Appendix B canonical schema."""

    __tablename__ = "decisions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    course_row_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses_sending.id"), nullable=False, index=True
    )
    decision_class: Mapped[DecisionClass] = mapped_column(
        SAEnum(DecisionClass, name="decision_class"), nullable=False
    )
    receiving_course_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("courses_receiving.id")
    )
    confidence_raw: Mapped[float | None] = mapped_column(Numeric(4, 3))
    confidence_calibrated: Mapped[float | None] = mapped_column(Numeric(4, 3))
    confidence_tier: Mapped[ConfidenceTier | None] = mapped_column(
        SAEnum(ConfidenceTier, name="confidence_tier")
    )
    prediction_set: Mapped[list | None] = mapped_column(ARRAY(PGUUID(as_uuid=True)))
    top_candidates: Mapped[dict | None] = mapped_column(JSONB)
    evidence_spans: Mapped[dict | None] = mapped_column(JSONB)
    prior_decisions_cited: Mapped[list | None] = mapped_column(ARRAY(PGUUID(as_uuid=True)))
    llm_rationale: Mapped[str | None] = mapped_column(Text)
    llm_rationale_grounded: Mapped[bool | None] = mapped_column(Boolean)
    rubric_scores: Mapped[dict | None] = mapped_column(JSONB)
    stage_matched: Mapped[StageMatched | None] = mapped_column(
        SAEnum(StageMatched, name="stage_matched")
    )
    embedding_model_version: Mapped[str | None] = mapped_column(String(200))
    reranker_model_version: Mapped[str | None] = mapped_column(String(200))
    llm_model_version: Mapped[str | None] = mapped_column(String(200))
    input_hash: Mapped[str | None] = mapped_column(String(64))
    anomaly_flags: Mapped[list | None] = mapped_column(ARRAY(String))
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("evaluators.id"))
    override_reason_code: Mapped[OverrideReasonCode | None] = mapped_column(
        SAEnum(OverrideReasonCode, name="override_reason_code")
    )
    override_rationale: Mapped[str | None] = mapped_column(Text)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MatchCandidate(Base):
    """Top-K retrieval candidates per course row — intermediate matching stage output."""

    __tablename__ = "match_candidates"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    course_row_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses_sending.id"), nullable=False, index=True
    )
    receiving_course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses_receiving.id"), nullable=False
    )
    stage: Mapped[str] = mapped_column(String(50))  # bm25 | dense | rrf | cross_encoder
    score: Mapped[float | None] = mapped_column(Numeric(6, 4))
    rank: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
