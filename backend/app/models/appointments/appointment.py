
import uuid
from datetime import datetime

from sqlalchemy import (
    String,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    CheckConstraint,
    Index,
    func,
    text,
    column,
    literal_column,
)

from sqlalchemy.dialects.postgresql import UUID, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Appointment(Base):
    __tablename__ = "appointments"

    __table_args__ = (
        CheckConstraint(
            "start_at < end_at",
            name="ck_appointment_time_range",
        ),
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'cancelled', 'completed', 'no_show')",
            name="ck_appointment_status",
        ),
        Index(
            "ix_appointments_doctor_time",
            "doctor_id",
            "start_at",
            "end_at",
        ),
        Index(
            "ix_appointments_patient",
            "patient_id",
            "start_at",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "patient_id"],
            ["users.clinic_id", "users.id"],
            name="fk_appointments_clinic_patient",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "doctor_id"],
            ["doctors.clinic_id", "doctors.id"],
            name="fk_appointments_clinic_doctor",
        ),
        ExcludeConstraint(
            ("doctor_id", "="),
            (
                func.tstzrange(
                    column("start_at"),
                    column("end_at"),
                    literal_column("'[)'"),
                ),
                "&&",
            ),
            where=text("status IN ('pending', 'confirmed')"),
            using="gist",
            name="ex_appointments_no_doctor_overlap",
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

    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    start_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    end_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="confirmed",
    )

    reason: Mapped[str | None] = mapped_column(
        String(500),
    )

    cancellation_reason: Mapped[str | None] = mapped_column(
        String(500),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
