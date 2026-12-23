
from datetime import date
from uuid import UUID
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import SessionLocal
from app.services.clinics.clinic_service import (
    get_clinic_information as fetch_clinic_information,
    get_clinic_specialisations as fetch_clinic_specialisations,
    get_clinic_holidays as fetch_clinic_holidays,
)


def get_clinic_information(
    clinic_id: str,
    session_factory: sessionmaker = SessionLocal,
) -> dict:
    """Retrieve basic information about a clinic."""

    try:
        parsed_clinic_id = UUID(clinic_id)
    except ValueError:
        return {"error": "Invalid clinic ID."}

    db: Session = session_factory()
    try:
        clinic = fetch_clinic_information(
            db=db,
            clinic_id=parsed_clinic_id,
        )

        if clinic is None:
            return {"error": "Clinic not found or inactive."}

        return clinic
    finally:
        db.close()


def get_clinic_specialisations(
    clinic_id: str,
    session_factory: sessionmaker = SessionLocal,
) -> dict:
    """Retrieve specialisations offered by a clinic."""

    try:
        parsed_clinic_id = UUID(clinic_id)
    except ValueError:
        return {"error": "Invalid clinic ID."}

    db: Session = session_factory()
    try:
        specialisations = fetch_clinic_specialisations(
            db=db,
            clinic_id=parsed_clinic_id,
        )
        return {"specialisations": specialisations}
    finally:
        db.close()


def get_clinic_holidays(
    clinic_id: str,
    start_date: str | None = None,
    end_date: str | None = None,
    session_factory: sessionmaker = SessionLocal,
) -> dict:
    """Retrieve clinic holidays within an optional date range."""

    try:
        parsed_clinic_id = UUID(clinic_id)

        parsed_start_date = (
            date.fromisoformat(start_date) if start_date else None
        )
        parsed_end_date = (
            date.fromisoformat(end_date) if end_date else None
        )

        if (
            parsed_start_date
            and parsed_end_date
            and parsed_start_date > parsed_end_date
        ):
            return {"error": "Start date cannot be after end date."}

    except ValueError:
        return {"error": "Invalid clinic ID or date format."}

    db: Session = session_factory()
    try:
        holidays = fetch_clinic_holidays(
            db=db,
            clinic_id=parsed_clinic_id,
            start_date=parsed_start_date,
            end_date=parsed_end_date,
        )
        return {"holidays": holidays}
    finally:
        db.close()
