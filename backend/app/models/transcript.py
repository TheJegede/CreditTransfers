import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TranscriptStatus(str, enum.Enum):
    uploaded = "uploaded"
    parsing = "parsing"
    matching = "matching"
    review = "review"
    complete = "complete"
    failed = "failed"


class Transcript(Base):
    __tablename__ = "transcripts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("students.id"))
    sending_institution_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institutions.id"))
    upload_path: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[TranscriptStatus] = mapped_column(
        SAEnum(TranscriptStatus, name="transcript_status"),
        default=TranscriptStatus.uploaded,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
