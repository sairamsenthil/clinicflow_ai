
import uuid

from sqlalchemy import (
    String,
    Boolean,
    Integer,
    ForeignKey,
    ForeignKeyConstraint,
    CheckConstraint,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Doctor(Base):
    __tablename__ = "doctors"

    __table_args__ = (
        CheckConstraint(
            "appointment_duration_minutes > 0",
            name="ck_doctors_appointment_duration",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            name="uq_doctors_clinic_id_id",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "specialisation_id"],
            ["specialisations.clinic_id", "specialisations.id"],
            name="fk_doctors_clinic_specialisation",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    specialisation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    full_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    qualification: Mapped[str | None] = mapped_column(
        String(200),
    )

    appointment_duration_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=30,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
