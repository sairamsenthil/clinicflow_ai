from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.clinic.clinic import Clinic
from app.models.clinic.doctor import Doctor
from app.models.clinic.doctor_schedule import DoctorSchedule
from app.models.clinic.doctor_leave import DoctorLeave
from app.models.clinic.clinic_holiday import ClinicHoliday
from app.models.appointments.appointment import Appointment


ACTIVE_APPOINTMENT_STATUSES = ("pending", "confirmed")


def get_available_slots(
    db: Session,
    doctor_id,
    clinic_id,
    appointment_date: date,
):
    doctor = (
        db.query(Doctor)
        .filter(
            Doctor.id == doctor_id,
            Doctor.clinic_id == clinic_id,
            Doctor.is_active.is_(True),
        )
        .first()
    )

    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found or inactive.",
        )

    clinic = (
        db.query(Clinic)
        .filter(
            Clinic.id == doctor.clinic_id,
            Clinic.is_active.is_(True),
        )
        .first()
    )

    if clinic is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clinic not found or inactive.",
        )

    clinic_timezone = ZoneInfo(clinic.timezone)

    if appointment_date < datetime.now(clinic_timezone).date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot check availability for a past date.",
        )

    holiday = (
        db.query(ClinicHoliday)
        .filter(
            ClinicHoliday.clinic_id == clinic.id,
            ClinicHoliday.holiday_date == appointment_date,
        )
        .first()
    )

    if holiday is not None:
        return []

    schedules = (
        db.query(DoctorSchedule)
        .filter(
            DoctorSchedule.doctor_id == doctor.id,
            DoctorSchedule.weekday == appointment_date.weekday(),
            DoctorSchedule.is_active.is_(True),
        )
        .order_by(DoctorSchedule.start_time)
        .all()
    )

    if not schedules:
        return []

    day_start = datetime.combine(
        appointment_date,
        datetime.min.time(),
        tzinfo=clinic_timezone,
    )
    day_end = day_start + timedelta(days=1)

    existing_appointments = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor.id,
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
            Appointment.start_at < day_end,
            Appointment.end_at > day_start,
        )
        .all()
    )

    doctor_leaves = (
        db.query(DoctorLeave)
        .filter(
            DoctorLeave.doctor_id == doctor.id,
            DoctorLeave.start_at < day_end,
            DoctorLeave.end_at > day_start,
        )
        .all()
    )

    duration = timedelta(
        minutes=doctor.appointment_duration_minutes
    )

    now = datetime.now(clinic_timezone)
    available_slots = []

    for schedule in schedules:
        slot_start = datetime.combine(
            appointment_date,
            schedule.start_time,
            tzinfo=clinic_timezone,
        )

        schedule_end = datetime.combine(
            appointment_date,
            schedule.end_time,
            tzinfo=clinic_timezone,
        )

        while slot_start + duration <= schedule_end:
            slot_end = slot_start + duration

            generated_slot_conflict = any(
                existing["start_at"] < slot_end
                and existing["end_at"] > slot_start
                for existing in available_slots
            )

            appointment_conflict = any(
                existing.start_at < slot_end
                and existing.end_at > slot_start
                for existing in existing_appointments
            )

            leave_conflict = any(
                leave.start_at < slot_end
                and leave.end_at > slot_start
                for leave in doctor_leaves
            )

            if (
                slot_start > now
                and not appointment_conflict
                and not leave_conflict
                and not generated_slot_conflict
            ):
                available_slots.append(
                    {
                        "start_at": slot_start,
                        "end_at": slot_end,
                    }
                )

            slot_start = slot_end

    return available_slots