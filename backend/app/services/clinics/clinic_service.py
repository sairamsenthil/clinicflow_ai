
from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.clinic.clinic import Clinic
from app.models.clinic.specialisation import Specialisation
from app.models.clinic.clinic_holiday import ClinicHoliday


def get_clinic_information(
    db: Session,
    clinic_id: UUID,
) -> dict | None:
    """
    Retrieve basic information about an active clinic.
    """

    clinic = db.scalar(
        select(Clinic).where(
            Clinic.id == clinic_id,
            Clinic.is_active.is_(True),
        )
    )

    if clinic is None:
        return None

    return {
        "clinic_id": str(clinic.id),
        "name": clinic.name,
        "phone": clinic.phone,
        "email": clinic.email,
        "address": clinic.address,
        "timezone": clinic.timezone,
    }


def get_clinic_specialisations(
    db: Session,
    clinic_id: UUID,
) -> list[dict]:
    """
    Retrieve specialisations belonging to an active clinic.
    """

    statement = (
        select(Specialisation)
        .join(
            Clinic,
            Specialisation.clinic_id == Clinic.id,
        )
        .where(
            Specialisation.clinic_id == clinic_id,
            Clinic.is_active.is_(True),
        )
        .order_by(Specialisation.name)
    )

    specialisations = db.scalars(statement).all()

    return [
        {
            "specialisation_id": str(item.id),
            "name": item.name,
            "description": item.description,
        }
        for item in specialisations
    ]


def get_clinic_holidays(
    db: Session,
    clinic_id: UUID,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[dict]:
    """
    Retrieve clinic holidays, optionally within a date range.
    """

    statement = (
        select(ClinicHoliday)
        .join(
            Clinic,
            ClinicHoliday.clinic_id == Clinic.id,
        )
        .where(
            ClinicHoliday.clinic_id == clinic_id,
            Clinic.is_active.is_(True),
        )
    )

    if start_date:
        statement = statement.where(
            ClinicHoliday.holiday_date >= start_date
        )

    if end_date:
        statement = statement.where(
            ClinicHoliday.holiday_date <= end_date
        )

    statement = statement.order_by(
        ClinicHoliday.holiday_date
    )

    holidays = db.scalars(statement).all()

    return [
        {
            "holiday_date": item.holiday_date.isoformat(),
            "name": item.name,
        }
        for item in holidays
    ]
