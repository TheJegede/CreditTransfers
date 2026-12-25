import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AppealStatus(str, enum.Enum):
    submitted = "submitted"
    under_review = "under_review"
    resolved_upheld = "resolved_upheld"
    resolved_reversed = "resolved_reversed"
    withdrawn = "withdrawn"


class AppealReasonCode(str, enum.Enum):
    additional_evidence = "additional_evidence"
    policy_misapplication = "policy_misapplication"
    equivalent_outcomes = "equivalent_outcomes"
    other = "other"


class Appeal(Base):
    __tablename__ = "appeals"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    decision_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("decisions.id"), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("students.id"), nullable=False)
    reason_code: Mapped[AppealReasonCode] = mapped_column(
        SAEnum(AppealReasonCode, name="appeal_reason_code"), nullable=False
    )
    statement: Mapped[str | None] = mapped_column(Text)
    document_path: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[AppealStatus] = mapped_column(
        SAEnum(AppealStatus, name="appeal_status"), default=AppealStatus.submitted
    )
    sla_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    """Append-only event log — ADR-004. INSERT-only enforced via DB trigger."""

    __tablename__ = "audit_log"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[uuid.UUID | None]
    actor_id: Mapped[uuid.UUID | None]
    actor_type: Mapped[str | None] = mapped_column(String(50))  # evaluator | student | system
    payload: Mapped[dict | None] = mapped_column(JSONB)
    model_version: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ModelVersion(Base):
    """Model version changelog — tracks accuracy delta per deployment."""

    __tablename__ = "model_versions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    component: Mapped[str] = mapped_column(
        String(100), nullable=False
    )  # embedding | reranker | llm_judge
    model_id: Mapped[str] = mapped_column(String(200), nullable=False)
    deployed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    accuracy_delta: Mapped[float | None] = mapped_column(Numeric(5, 4))
    human_agreement_rate: Mapped[float | None] = mapped_column(Numeric(5, 4))
    override_rate: Mapped[float | None] = mapped_column(Numeric(5, 4))
    notes: Mapped[str | None] = mapped_column(Text)
