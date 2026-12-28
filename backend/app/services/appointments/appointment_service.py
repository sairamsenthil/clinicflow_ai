
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from uuid import UUID
import hashlib
import json
from sqlalchemy import select
from app.models.clinic.doctor import Doctor
from app.models.clinic.clinic import Clinic
from app.models.clinic.specialisation import Specialisation

from sqlalchemy.dialects.postgresql import insert

from app.models.operations.idempotency_record import IdempotencyRecord
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.clinic.clinic import Clinic
from app.models.clinic.doctor import Doctor
from app.models.clinic.doctor_schedule import DoctorSchedule
from app.models.clinic.doctor_leave import DoctorLeave
from app.models.clinic.clinic_holiday import ClinicHoliday
from app.models.appointments.appointment import Appointment
from app.models.operations.audit_log import AuditLog
from app.models.users.user import User
from app.schemas.appointment import AppointmentCreate, AppointmentResponse
from app.services.appointments.appointment_validation import (
    ACTIVE_APPOINTMENT_STATUSES,
    validate_appointment_slot,
)
 
def create_appointment(
    db: Session,
    current_user: User,
    payload: AppointmentCreate,
    idempotency_key: str,
) -> Appointment | AppointmentResponse:
    """
    Create an appointment with idempotency protection.
    """

    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can create appointments.",
        )

    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive.",
        )

    if not idempotency_key or not idempotency_key.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Idempotency-Key cannot be empty.",
        )

    if len(idempotency_key) > 255:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Idempotency-Key cannot exceed 255 characters.",
        )

    idempotency_key = idempotency_key.strip()

    request_data = {
        "doctor_id": str(payload.doctor_id),
        "start_at": payload.start_at.astimezone(timezone.utc).isoformat(),
        "end_at": payload.end_at.astimezone(timezone.utc).isoformat(),
    }

    request_hash = hashlib.sha256(
        json.dumps(
            request_data,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    try:
        # 1. Atomically claim the idempotency key.
        now = datetime.now(timezone.utc)

        claim_statement = (
            insert(IdempotencyRecord)
            .values(
                clinic_id=current_user.clinic_id,
                user_id=current_user.id,
                idempotency_key=idempotency_key,
                request_hash=request_hash,
                status="processing",
                expires_at=now + timedelta(hours=24),
            )
            .on_conflict_do_update(
                constraint="uq_idempotency_clinic_key",
                set_={
                    "request_hash": request_hash,
                    "status": "processing",
                    "response_data": None,
                    "created_at": now,
                    "expires_at": now + timedelta(hours=24),
                },
                where=(
                    (IdempotencyRecord.user_id == current_user.id)
                    & (IdempotencyRecord.expires_at.is_not(None))
                    & (IdempotencyRecord.expires_at <= now)
                ),
            )
            .returning(IdempotencyRecord.id)
        )

        claimed_id = db.scalar(claim_statement)

        # 2. If the key already exists, inspect the existing record.
        if claimed_id is None:
            existing_record = db.scalar(
                select(IdempotencyRecord)
                .where(
                    IdempotencyRecord.clinic_id == current_user.clinic_id,
                    IdempotencyRecord.idempotency_key == idempotency_key,
                )
                .with_for_update()
            )

            if existing_record is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Unable to process this request. Please retry.",
                )

            if existing_record.user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This idempotency key cannot be reused.",
                )

            if existing_record.request_hash != request_hash:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Idempotency key was already used with a different request.",
                )

            if existing_record.status == "completed":
                db.commit()
                return AppointmentResponse(
                    **existing_record.response_data
                )

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This request is still being processed. Please retry shortly.",
            )

        # 3. Validate the appointment slot.
        doctor, start_utc, end_utc = validate_appointment_slot(
            db=db,
            current_user=current_user,
            doctor_id=payload.doctor_id,
            start_at=payload.start_at,
            end_at=payload.end_at,
        )

        # 4. Create the appointment.
        appointment = Appointment(
            clinic_id=current_user.clinic_id,
            patient_id=current_user.id,
            doctor_id=doctor.id,
            start_at=start_utc,
            end_at=end_utc,
            status="confirmed",
        )

        db.add(appointment)
        db.flush()

        # 5. Create audit log.
        audit_log = AuditLog(
            clinic_id=current_user.clinic_id,
            user_id=current_user.id,
            action="appointment.created",
            resource_type="appointment",
            resource_id=str(appointment.id),
            details={
                "doctor_id": str(doctor.id),
                "appointment_start": start_utc.isoformat(),
                "appointment_end": end_utc.isoformat(),
                "status": appointment.status,
            },
        )

        db.add(audit_log)

        # 6. Mark the idempotency record as completed.
        idempotency_record = db.get(
            IdempotencyRecord,
            claimed_id,
        )

        if idempotency_record is None:
            raise RuntimeError(
                "Idempotency record disappeared during appointment creation."
            )
        
        db.refresh(idempotency_record)

        idempotency_record.status = "completed"
        idempotency_record.response_data = {
            "id": str(appointment.id),
            "clinic_id": str(appointment.clinic_id),
            "patient_id": str(appointment.patient_id),
            "doctor_id": str(appointment.doctor_id),
            "start_at": appointment.start_at.isoformat(),
            "end_at": appointment.end_at.isoformat(),
            "status": appointment.status,
            "created_at": appointment.created_at.isoformat(),
        }

        # 7. Commit appointment, audit log and idempotency record together.
        db.commit()
        db.refresh(appointment)

        return appointment

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError as exc:
        db.rollback()

        constraint_name = getattr(
            getattr(exc.orig, "diag", None),
            "constraint_name",
            None,
        )

        if constraint_name == "ex_appointments_no_doctor_overlap":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Doctor was booked by another request. Please choose another time.",
            ) from exc

        if constraint_name == "ex_appointments_no_patient_overlap":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have an overlapping appointment.",
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise


def get_my_appointments(
    db: Session,
    current_user: User,
) -> list[dict]:
    """
    Retrieve patient appointments with doctor, specialisation,
    and clinic details.
    """

    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can view their appointments.",
        )

    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive.",
        )

    statement = (
        select(
            Appointment,
            Doctor.full_name.label("doctor_name"),
            Doctor.qualification.label("doctor_qualification"),
            Specialisation.name.label("specialisation_name"),
            Clinic.name.label("clinic_name"),
            Clinic.address.label("clinic_address"),
            Clinic.phone.label("clinic_phone"),
            Clinic.email.label("clinic_email"),
        )
        .join(
            Doctor,
            (Doctor.id == Appointment.doctor_id)
            & (Doctor.clinic_id == Appointment.clinic_id),
        )
        .join(
            Specialisation,
            (Specialisation.id == Doctor.specialisation_id)
            & (Specialisation.clinic_id == Doctor.clinic_id),
        )
        .join(
            Clinic,
            Clinic.id == Appointment.clinic_id,
        )
        .where(
            Appointment.clinic_id == current_user.clinic_id,
            Appointment.patient_id == current_user.id,
        )
        .order_by(Appointment.start_at.desc())
    )

    results = db.execute(statement).all()

    appointments = []

    for row in results:
        appointment = row[0]

        appointments.append({
            "id": appointment.id,
            "clinic_id": appointment.clinic_id,
            "patient_id": appointment.patient_id,
            "doctor_id": appointment.doctor_id,
            "start_at": appointment.start_at,
            "end_at": appointment.end_at,
            "status": appointment.status,
            "created_at": appointment.created_at,
            "doctor_name": row.doctor_name,
            "doctor_qualification": row.doctor_qualification,
            "specialisation_name": row.specialisation_name,
            "clinic_name": row.clinic_name,
            "clinic_address": row.clinic_address,
            "clinic_phone": row.clinic_phone,
            "clinic_email": row.clinic_email,
        })
    
    return appointments


def cancel_appointment(
    db: Session,
    current_user: User,
    appointment_id: UUID,
) -> Appointment | AppointmentResponse:
    """
    Cancel an upcoming appointment belonging to the authenticated patient.
    """

    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can cancel appointments.",
        )

    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive.",
        )

    try:
        appointment = db.scalar(
            select(Appointment).where(
                Appointment.id == appointment_id,
                Appointment.clinic_id == current_user.clinic_id,
                Appointment.patient_id == current_user.id,
            ).with_for_update()
        )

        if appointment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Appointment not found.",
            )

        if appointment.status not in ACTIVE_APPOINTMENT_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This appointment cannot be cancelled.",
            )

        if appointment.start_at <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Past or ongoing appointments cannot be cancelled.",
            )

        appointment.status = "cancelled"

        audit_log = AuditLog(
            clinic_id=current_user.clinic_id,
            user_id=current_user.id,
            action="appointment.cancelled",
            resource_type="appointment",
            resource_id=str(appointment.id),
            details={
                "doctor_id": str(appointment.doctor_id),
                "appointment_start": appointment.start_at.isoformat(),
                "appointment_end": appointment.end_at.isoformat(),
                "status": "cancelled",
            },
        )

        db.add(audit_log)
        db.commit()
        db.refresh(appointment)

        return appointment

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


def reschedule_appointment(
    db: Session,
    current_user: User,
    appointment_id: UUID,
    payload: AppointmentCreate,
) -> Appointment:
    """
    Reschedule an existing appointment belonging to the authenticated patient.
    """

    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can reschedule appointments.",
        )

    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive.",
        )

    try:
        # 1. Retrieve and lock the existing appointment
        appointment = db.scalar(
            select(Appointment)
            .where(
                Appointment.id == appointment_id,
                Appointment.clinic_id == current_user.clinic_id,
                Appointment.patient_id == current_user.id,
            )
            .with_for_update()
        )

        if appointment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Appointment not found.",
            )

        # 2. Validate appointment status
        if appointment.status not in ACTIVE_APPOINTMENT_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This appointment cannot be rescheduled.",
            )

        # 3. Prevent rescheduling past or ongoing appointments
        if appointment.start_at <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Past or ongoing appointments cannot be rescheduled.",
            )

        # 4. Preserve old appointment details for audit logging
        old_doctor_id = appointment.doctor_id
        old_start_at = appointment.start_at
        old_end_at = appointment.end_at

        # 5. Validate the new slot
        doctor, start_utc, end_utc = validate_appointment_slot(
            db=db,
            current_user=current_user,
            doctor_id=payload.doctor_id,
            start_at=payload.start_at,
            end_at=payload.end_at,
            exclude_appointment_id=appointment.id,
        )

        # 6. Update the existing appointment
        appointment.doctor_id = doctor.id
        appointment.start_at = start_utc
        appointment.end_at = end_utc

        # 7. Create audit log
        audit_log = AuditLog(
            clinic_id=current_user.clinic_id,
            user_id=current_user.id,
            action="appointment.rescheduled",
            resource_type="appointment",
            resource_id=str(appointment.id),
            details={
                "old_doctor_id": str(old_doctor_id),
                "new_doctor_id": str(doctor.id),
                "old_start_at": old_start_at.isoformat(),
                "old_end_at": old_end_at.isoformat(),
                "new_start_at": start_utc.isoformat(),
                "new_end_at": end_utc.isoformat(),
            },
        )

        db.add(audit_log)

        # 8. Commit both changes together
        db.commit()
        db.refresh(appointment)

        return appointment

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError as exc:
        db.rollback()

        constraint_name = getattr(
            getattr(exc.orig, "diag", None),
            "constraint_name",
            None,
        )

        if constraint_name in (
            "ex_appointments_no_doctor_overlap",
            "ex_appointments_no_patient_overlap",
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The requested appointment slot is no longer available.",
            ) from exc

        raise

    except Exception:
        db.rollback()
        raise
