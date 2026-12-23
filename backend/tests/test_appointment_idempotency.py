
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy import func
from app.models.appointments.appointment import Appointment
from app.models.operations.idempotency_record import IdempotencyRecord
from app.schemas.appointment import AppointmentCreate
from app.services.appointments.appointment_service import create_appointment


def get_future_monday_slot():
    now = datetime.now(timezone.utc)
    days_ahead = (7 - now.weekday()) % 7

    if days_ahead == 0:
        days_ahead = 7

    next_monday = (now + timedelta(days=days_ahead)).date()

    start_at = datetime(
        next_monday.year,
        next_monday.month,
        next_monday.day,
        10,
        0,
        tzinfo=timezone(timedelta(hours=5, minutes=30)),
    )

    return start_at, start_at + timedelta(minutes=30)


def create_payload(doctor_id):
    start_at, end_at = get_future_monday_slot()

    return AppointmentCreate(
        doctor_id=doctor_id,
        start_at=start_at,
        end_at=end_at,
    )


def test_new_idempotency_key_creates_appointment(
    db_session,
    clinic_setup,
):
    patient = clinic_setup["patient"]
    doctor = clinic_setup["doctor"]
    payload = create_payload(doctor.id)

    result = create_appointment(
        db=db_session,
        current_user=patient,
        payload=payload,
        idempotency_key="test-new-booking-001",
    )

    assert isinstance(result, Appointment)
    assert result.patient_id == patient.id
    assert result.doctor_id == doctor.id
    assert result.status == "confirmed"

    record = db_session.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.idempotency_key == "test-new-booking-001"
        )
    )

    assert record is not None
    assert record.status == "completed"
    assert record.response_data["id"] == str(result.id)


def test_same_key_and_same_request_returns_original_appointment(
    db_session,
    clinic_setup,
):
    patient = clinic_setup["patient"]
    doctor = clinic_setup["doctor"]
    payload = create_payload(doctor.id)

    first_result = create_appointment(
        db_session,
        patient,
        payload,
        "test-replay-001",
    )

    replay_result = create_appointment(
        db_session,
        patient,
        payload,
        "test-replay-001",
    )

    assert first_result.id == replay_result.id

    appointment_count = db_session.scalar(
        select(Appointment.id).where(
            Appointment.patient_id == patient.id
        )
    )

    assert appointment_count == first_result.id


def test_same_key_with_different_request_returns_409(
    db_session,
    clinic_setup,
):
    patient = clinic_setup["patient"]
    doctor = clinic_setup["doctor"]

    first_payload = create_payload(doctor.id)

    start_at, end_at = get_future_monday_slot()
    second_payload = AppointmentCreate(
        doctor_id=doctor.id,
        start_at=start_at + timedelta(hours=1),
        end_at=end_at + timedelta(hours=1),
    )

    create_appointment(
        db_session,
        patient,
        first_payload,
        "test-mismatch-001",
    )

    with pytest.raises(HTTPException) as exc_info:
        create_appointment(
            db_session,
            patient,
            second_payload,
            "test-mismatch-001",
        )

    assert exc_info.value.status_code == 409
    assert (
        exc_info.value.detail
        == "Idempotency key was already used with a different request."
    )


def test_expired_key_can_be_reused(
    db_session,
    clinic_setup,
):
    patient = clinic_setup["patient"]
    doctor = clinic_setup["doctor"]

    payload = create_payload(doctor.id)
    old_hash = "a" * 64

    old_record = IdempotencyRecord(
        clinic_id=patient.clinic_id,
        user_id=patient.id,
        idempotency_key="test-expired-001",
        request_hash=old_hash,
        status="completed",
        response_data={"old": "response"},
        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )

    db_session.add(old_record)
    db_session.flush()

    result = create_appointment(
        db_session,
        patient,
        payload,
        "test-expired-001",
    )

    assert isinstance(result, Appointment)
    assert result.status == "confirmed"

    updated_record = db_session.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.idempotency_key == "test-expired-001"
        )
    )

    assert updated_record.status == "completed"
    assert updated_record.request_hash != old_hash
    assert updated_record.response_data["id"] == str(result.id)


def test_unexpired_key_cannot_be_reused(
    db_session,
    clinic_setup,
):
    patient = clinic_setup["patient"]
    doctor = clinic_setup["doctor"]

    payload = create_payload(doctor.id)

    old_record = IdempotencyRecord(
        clinic_id=patient.clinic_id,
        user_id=patient.id,
        idempotency_key="test-unexpired-001",
        request_hash="b" * 64,
        status="completed",
        response_data={"old": "response"},
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )

    db_session.add(old_record)
    db_session.flush()

    with pytest.raises(HTTPException) as exc_info:
        create_appointment(
            db_session,
            patient,
            payload,
            "test-unexpired-001",
        )

    assert exc_info.value.status_code == 409
    assert (
        exc_info.value.detail
        == "Idempotency key was already used with a different request."
    )
