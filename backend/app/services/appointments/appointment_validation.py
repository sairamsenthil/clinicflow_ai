from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.clinic.clinic import Clinic
from app.models.clinic.doctor import Doctor
from app.models.clinic.doctor_schedule import DoctorSchedule
from app.models.clinic.doctor_leave import DoctorLeave
from app.models.clinic.clinic_holiday import ClinicHoliday
from app.models.appointments.appointment import Appointment
from app.models.users.user import User

ACTIVE_APPOINTMENT_STATUSES = ("pending", "confirmed")

def validate_appointment_slot(
    db: Session,
    current_user: User,
    doctor_id: UUID,
    start_at: datetime,
    end_at: datetime,
    exclude_appointment_id: UUID | None = None,
) -> tuple[Doctor, datetime, datetime]:

    # 1. Validate clinic
    clinic = db.scalar(
        select(Clinic).where(
            Clinic.id == current_user.clinic_id,
            Clinic.is_active.is_(True),
        )
    )

    if clinic is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Clinic is inactive or unavailable.",
        )

    try:
        clinic_timezone = ZoneInfo(clinic.timezone)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Clinic timezone configuration is invalid.",
        ) from exc

    # 2. Validate timestamps
    if (
        start_at.tzinfo is None
        or start_at.utcoffset() is None
        or end_at.tzinfo is None
        or end_at.utcoffset() is None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Appointment timestamps must include timezone information.",
        )

    start_utc = start_at.astimezone(timezone.utc)
    end_utc = end_at.astimezone(timezone.utc)

    if start_utc <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Appointment must be scheduled in the future.",
        )

    if start_utc >= end_utc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Appointment end time must be after start time.",
        )

    local_start = start_utc.astimezone(clinic_timezone)
    local_end = end_utc.astimezone(clinic_timezone)

    if local_start.date() != local_end.date():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Appointments cannot span multiple calendar days.",
        )

    # 3. Validate doctor
    doctor = db.scalar(
        select(Doctor).where(
            Doctor.id == doctor_id,
            Doctor.clinic_id == current_user.clinic_id,
            Doctor.is_active.is_(True),
        )
    )

    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found or unavailable.",
        )

    # 4. Validate duration
    requested_duration = (
        end_utc - start_utc
    ).total_seconds() / 60

    if requested_duration != doctor.appointment_duration_minutes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Appointment duration must be "
                f"{doctor.appointment_duration_minutes} minutes."
            ),
        )

    # 5. Validate clinic holiday
    holiday = db.scalar(
        select(ClinicHoliday).where(
            ClinicHoliday.clinic_id == current_user.clinic_id,
            ClinicHoliday.holiday_date == local_start.date(),
        )
    )

    if holiday is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Clinic is closed on {holiday.name}.",
        )

    # 6. Validate doctor schedule
    schedule = db.scalar(
        select(DoctorSchedule).where(
            DoctorSchedule.doctor_id == doctor.id,
            DoctorSchedule.weekday == local_start.weekday(),
            DoctorSchedule.is_active.is_(True),
            DoctorSchedule.start_time <= local_start.time(),
            DoctorSchedule.end_time >= local_end.time(),
        )
    )

    if schedule is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Doctor is not available during the requested time.",
        )

    # 7. Validate doctor leave
    doctor_leave = db.scalar(
        select(DoctorLeave).where(
            DoctorLeave.doctor_id == doctor.id,
            DoctorLeave.start_at < end_utc,
            DoctorLeave.end_at > start_utc,
        )
    )

    if doctor_leave is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Doctor is on leave during the requested time.",
        )

    # 8. Check doctor conflicts, excluding current appointment
    doctor_query = select(Appointment.id).where(
        Appointment.clinic_id == current_user.clinic_id,
        Appointment.doctor_id == doctor.id,
        Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
        Appointment.start_at < end_utc,
        Appointment.end_at > start_utc,
    )

    if exclude_appointment_id is not None:
        doctor_query = doctor_query.where(
            Appointment.id != exclude_appointment_id
        )

    doctor_conflict = db.scalar(doctor_query.limit(1))
    if doctor_conflict is not None:
        raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Doctor already has an appointment during this time.",
    )

    # 9. Check patient conflicts, excluding current appointment
    patient_query = select(Appointment.id).where(
        Appointment.clinic_id == current_user.clinic_id,
        Appointment.patient_id == current_user.id,
        Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
        Appointment.start_at < end_utc,
        Appointment.end_at > start_utc,
    )

    if exclude_appointment_id is not None:
        patient_query = patient_query.where(
            Appointment.id != exclude_appointment_id
        )

    patient_conflict = db.scalar(patient_query.limit(1))
    if patient_conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Patient already has an appointment during this time.",
        )

    return doctor, start_utc, end_utc
