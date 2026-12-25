import enum
import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import ARRAY, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CreditSystem(str, enum.Enum):
    semester = "semester"
    quarter = "quarter"
    ects = "ects"
    cats = "cats"
    unknown = "unknown"


class CourseLevel(str, enum.Enum):
    level_100 = "100"
    level_200 = "200"
    level_300 = "300"
    level_400 = "400"
    graduate = "graduate"
    unknown = "unknown"


class CourseSource(str, enum.Enum):
    pesc_xml = "pesc_xml"
    born_digital_pdf = "born_digital_pdf"
    ocr_paddle = "ocr_paddle"
    ocr_tesseract = "ocr_tesseract"
    llm_vision = "llm_vision"
    manual = "manual"


# Shared SAEnum instances — reuse the same object across tables so SQLAlchemy
# does not try to create the PostgreSQL enum type twice.
_course_level_type = SAEnum(
    CourseLevel,
    name="course_level",
    create_constraint=False,
    # store "100", not the member name "level_100"
    values_callable=lambda levels: [level.value for level in levels],
)
_credit_system_type = SAEnum(CreditSystem, name="credit_system", create_constraint=False)
_course_source_type = SAEnum(CourseSource, name="course_source", create_constraint=False)


class CourseReceiving(Base):
    """Receiving institution's course catalog."""

    __tablename__ = "courses_receiving"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    course_code: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    credits: Mapped[float | None] = mapped_column(Numeric(4, 1))
    level: Mapped[CourseLevel] = mapped_column(_course_level_type, default=CourseLevel.unknown)
    department: Mapped[str | None] = mapped_column(String(100), index=True)
    catalog_year: Mapped[int | None] = mapped_column(Integer)
    # Populated in Phase 2 — bge-m3 1024-dim dense embedding
    embedding: Mapped[list | None] = mapped_column(Vector(1024))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CourseSending(Base):
    """Transcript course rows from sending institutions (canonical schema — Appendix A)."""

    __tablename__ = "courses_sending"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcripts.id"), nullable=False, index=True
    )
    sending_institution_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institutions.id"))
    course_code: Mapped[str | None] = mapped_column(String(20))
    title: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    credits_raw: Mapped[float | None] = mapped_column(Numeric(4, 1))
    credits_normalized: Mapped[float | None] = mapped_column(Numeric(4, 1))
    credit_system: Mapped[CreditSystem] = mapped_column(
        _credit_system_type, default=CreditSystem.semester
    )
    grade: Mapped[str | None] = mapped_column(String(10))
    grade_normalized: Mapped[float | None] = mapped_column(Numeric(3, 1))
    term: Mapped[str | None] = mapped_column(String(50))
    term_year: Mapped[int | None] = mapped_column(Integer)
    course_level: Mapped[CourseLevel] = mapped_column(
        _course_level_type, default=CourseLevel.unknown
    )
    field_confidences: Mapped[dict | None] = mapped_column(JSONB)
    source: Mapped[CourseSource] = mapped_column(_course_source_type, default=CourseSource.manual)
    bbox: Mapped[dict | None] = mapped_column(JSONB)
    human_corrected_fields: Mapped[list | None] = mapped_column(ARRAY(String))
    anomaly_flags: Mapped[list | None] = mapped_column(ARRAY(String))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
