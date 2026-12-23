
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.clinic.doctor import Doctor
from app.models.clinic.specialisation import Specialisation


def search_doctors(
    db: Session,
    clinic_id: UUID,
    specialisation_name: str | None = None,
    doctor_name: str | None = None,
) -> list[dict]:
    """
    Search active doctors within a specific clinic.

    Supports filtering by specialisation and doctor name.
    """

    statement = (
        select(Doctor)
        .join(
            Specialisation,
            Doctor.specialisation_id == Specialisation.id,
        )
        .where(
            Doctor.clinic_id == clinic_id,
            Doctor.is_active.is_(True),
            Specialisation.clinic_id == clinic_id,
        )
    )

    if specialisation_name:
        statement = statement.where(
            Specialisation.name.ilike(
                f"%{specialisation_name.strip()}%"
            )
        )

    if doctor_name:
        statement = statement.where(
            Doctor.full_name.ilike(
                f"%{doctor_name.strip()}%"
            )
        )

    doctors = db.scalars(statement).all()

    if not doctors:
        return []

    specialisation_ids = {
        doctor.specialisation_id for doctor in doctors
    }

    specialisations = db.scalars(
        select(Specialisation).where(
            Specialisation.clinic_id == clinic_id,
            Specialisation.id.in_(specialisation_ids),
        )
    ).all()

    specialisation_map = {
        item.id: item.name for item in specialisations
    }

    return [
        {
            "doctor_id": str(doctor.id),
            "doctor_name": doctor.full_name,
            "qualification": doctor.qualification,
            "specialisation": specialisation_map.get(
                doctor.specialisation_id
            ),
            "appointment_duration_minutes": (
                doctor.appointment_duration_minutes
            ),
        }
        for doctor in doctors
    ]
