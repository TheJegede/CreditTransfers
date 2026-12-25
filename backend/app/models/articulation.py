import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ArticulationEntry(Base):
    """Known course equivalencies — Stage 1 exact-match lookup table."""

    __tablename__ = "articulation_table"
    __table_args__ = (
        UniqueConstraint(
            "sending_institution_id",
            "sending_course_code",
            name="uq_articulation_sender_code",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sending_institution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("institutions.id"), nullable=False, index=True
    )
    sending_course_code: Mapped[str] = mapped_column(String(20), nullable=False)
    receiving_course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses_receiving.id"), nullable=False
    )
    confidence: Mapped[float] = mapped_column(Numeric(4, 3), default=1.0)
    source: Mapped[str | None] = mapped_column(String(100))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
