import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class InstitutionType(str, enum.Enum):
    community_college = "community_college"
    four_year_public = "four_year_public"
    four_year_private = "four_year_private"
    online = "online"
    military = "military"
    foreign = "foreign"


class Institution(Base):
    __tablename__ = "institutions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    ipeds_unit_id: Mapped[str | None] = mapped_column(String(8), unique=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    type: Mapped[InstitutionType] = mapped_column(
        SAEnum(InstitutionType, name="institution_type"), nullable=False
    )
    state: Mapped[str | None] = mapped_column(String(2))
    accreditation_status: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
