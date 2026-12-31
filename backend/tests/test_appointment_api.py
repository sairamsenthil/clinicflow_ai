from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pytest
from sqlalchemy.orm import Session
from uuid import UUID, uuid4
from app.models.appointments.appointment import Appointment
from app.schemas.appointment import AppointmentCreate
from app.agent.graph import build_receptionist_graph
from langgraph.checkpoint.memory import InMemorySaver
from app.main import app
from app.api.v1.dependencies import get_current_user
from app.models.users.user import User
from app.models.clinic.clinic import Clinic

def get_future_slot():
    local_now = datetime.now(ZoneInfo("Asia/Kolkata"))
    next_day = local_now.date() + timedelta(days=1)

    # Find the next Monday if tomorrow is not Monday.
    days_until_monday = (7 - next_day.weekday()) % 7
    appointment_date = next_day + timedelta(days=days_until_monday)

    start_at = datetime.combine(
        appointment_date,
        datetime.min.time().replace(hour=10),
        tzinfo=ZoneInfo("Asia/Kolkata"),
    )

    return start_at, start_at + timedelta(minutes=30)


def test_book_appointment_api(api_client, clinic_setup):
    start_at, end_at = get_future_slot()

    response = api_client.post(
        "/api/v1/appointments/",
        headers={"Idempotency-Key": "api-test-booking-001"},
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )
    print("BOOKING API ERROR:", response.status_code, response.text)
    assert response.status_code == 201

    data = response.json()

    assert data["doctor_id"] == str(clinic_setup["doctor"].id)
    assert data["patient_id"] == str(clinic_setup["patient"].id)
    assert data["status"] == "confirmed"

def test_list_my_appointments_api(api_client, clinic_setup):
    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={"Idempotency-Key": "api-test-list-001"},
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201

    response = api_client.get("/api/v1/appointments/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["patient_id"] == str(
        clinic_setup["patient"].id
    )
def test_cancel_appointment_api(api_client, clinic_setup):
    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={"Idempotency-Key": "api-test-cancel-001"},
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201

    appointment_id = booking_response.json()["id"]

    response = api_client.patch(
        f"/api/v1/appointments/{appointment_id}/cancel"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"

def test_reschedule_appointment_api(api_client, clinic_setup):
    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={"Idempotency-Key": "api-test-reschedule-001"},
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201

    appointment_id = booking_response.json()["id"]

    new_start_at = start_at + timedelta(days=1)
    new_end_at = end_at + timedelta(days=1)

    response = api_client.patch(
        f"/api/v1/appointments/{appointment_id}/reschedule",
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": new_start_at.isoformat(),
            "end_at": new_end_at.isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"
    assert response.json()["start_at"] == new_start_at.isoformat()

def test_list_appointments_without_authentication_returns_401(api_client):
    from app.api.v1.dependencies import get_current_user
    from app.main import app

    original_override = app.dependency_overrides.pop(
        get_current_user,
        None,
    )

    try:
        response = api_client.get("/api/v1/appointments/")
        assert response.status_code == 401
    finally:
        if original_override is not None:
            app.dependency_overrides[get_current_user] = original_override

def test_patient_cannot_cancel_another_patients_appointment(
    api_client,
    clinic_setup,
    db_session,
):
    from app.models.users.user import User

    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={"Idempotency-Key": "api-test-ownership-001"},
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201
    appointment_id = booking_response.json()["id"]

    another_patient = User(
        clinic_id=clinic_setup["clinic"].id,
        full_name="Another Patient",
        email="another-patient@example.com",
        password_hash="test-only-password-hash",
        role="patient",
        is_active=True,
    )

    db_session.add(another_patient)
    db_session.flush()

    from app.api.v1.dependencies import get_current_user
    from app.main import app

    original_override = app.dependency_overrides[get_current_user]

    app.dependency_overrides[get_current_user] = (
        lambda: another_patient
    )

    try:
        response = api_client.patch(
            f"/api/v1/appointments/{appointment_id}/cancel"
        )

        assert response.status_code == 404
    finally:
        app.dependency_overrides[get_current_user] = original_override

def test_patient_cannot_view_another_patients_appointments(
    api_client,
    clinic_setup,
    db_session,
):
    from app.models.users.user import User
    from app.api.v1.dependencies import get_current_user
    from app.main import app

    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={"Idempotency-Key": "api-test-visibility-001"},
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201

    another_patient = User(
        clinic_id=clinic_setup["clinic"].id,
        full_name="Another Patient",
        email="visibility-patient@example.com",
        password_hash="test-only-password-hash",
        role="patient",
        is_active=True,
    )

    db_session.add(another_patient)
    db_session.flush()

    original_override = app.dependency_overrides[get_current_user]
    app.dependency_overrides[get_current_user] = lambda: another_patient

    try:
        response = api_client.get("/api/v1/appointments/")

        assert response.status_code == 200
        assert response.json() == []
    finally:
        app.dependency_overrides[get_current_user] = original_override

def test_check_doctor_availability_api(api_client, clinic_setup):
    start_at, _ = get_future_slot()

    response = api_client.get(
        "/api/v1/appointments/availability",
    params={
    "doctor_id": str(clinic_setup["doctor"].id),
    "appointment_date": start_at.date().isoformat(),
    },                  
    )

    assert response.status_code == 200

    slots = response.json()

    assert len(slots) == 16
    assert slots[0]["start_at"].endswith("+05:30")
    assert slots[0]["end_at"].endswith("+05:30")

def test_booked_slot_is_not_returned_as_available(
    api_client,
    clinic_setup,
):
    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={"Idempotency-Key": "api-test-availability-001"},
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201

    availability_response = api_client.get(
        "/api/v1/appointments/availability",
        params={
            "doctor_id": str(clinic_setup["doctor"].id),
            "appointment_date": start_at.date().isoformat(),
        },
    )

    assert availability_response.status_code == 200

    slots = availability_response.json()

    assert len(slots) == 15
    assert all(
        slot["start_at"] != start_at.isoformat()
        for slot in slots
    )

def test_doctor_leave_slots_are_not_available(
    api_client,
    clinic_setup,
    db_session,
):
    from app.models.clinic.doctor_leave import DoctorLeave

    start_at, end_at = get_future_slot()

    doctor_leave = DoctorLeave(
        doctor_id=clinic_setup["doctor"].id,
        start_at=start_at,
        end_at=end_at,
        reason="Test leave",
    )

    db_session.add(doctor_leave)
    db_session.flush()

    response = api_client.get(
        "/api/v1/appointments/availability",
        params={
            "doctor_id": str(clinic_setup["doctor"].id),
            "appointment_date": start_at.date().isoformat(),
        },
    )

    assert response.status_code == 200

    slots = response.json()

    assert len(slots) == 15
    assert all(
        slot["start_at"] != start_at.isoformat()
        for slot in slots
    )

def test_clinic_holiday_returns_no_available_slots(
    api_client,
    clinic_setup,
    db_session,
):
    from app.models.clinic.clinic_holiday import ClinicHoliday

    start_at, _ = get_future_slot()

    holiday = ClinicHoliday(
        clinic_id=clinic_setup["clinic"].id,
        holiday_date=start_at.date(),
        name="Test Clinic Holiday",
    )

    db_session.add(holiday)
    db_session.flush()

    response = api_client.get(
        "/api/v1/appointments/availability",
        params={
            "doctor_id": str(clinic_setup["doctor"].id),
            "appointment_date": start_at.date().isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json() == []

def test_past_date_availability_returns_400(
    api_client,
    clinic_setup,
):
    from datetime import date, timedelta

    past_date = date.today() - timedelta(days=1)

    response = api_client.get(
        "/api/v1/appointments/availability",
        params={
            "doctor_id": str(clinic_setup["doctor"].id),
            "appointment_date": past_date.isoformat(),
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Cannot check availability for a past date."
    )

def test_patient_cannot_check_another_clinics_doctor_availability(
    api_client,
    clinic_setup,
    db_session,
):
    import uuid

    from app.models.clinic.clinic import Clinic
    from app.models.clinic.specialisation import Specialisation
    from app.models.clinic.doctor import Doctor

    other_clinic = Clinic(
        name="Other Test Clinic",
        slug=f"other-clinic-{uuid.uuid4().hex[:8]}",
        timezone="Asia/Kolkata",
        is_active=True,
    )
    db_session.add(other_clinic)
    db_session.flush()

    specialisation = Specialisation(
        clinic_id=other_clinic.id,
        name="General Dentistry",
    )
    db_session.add(specialisation)
    db_session.flush()

    other_doctor = Doctor(
        clinic_id=other_clinic.id,
        specialisation_id=specialisation.id,
        full_name="Other Clinic Doctor",
        appointment_duration_minutes=30,
        is_active=True,
    )
    db_session.add(other_doctor)
    db_session.flush()

    response = api_client.get(
        "/api/v1/appointments/availability",
        params={
            "doctor_id": str(other_doctor.id),
            "appointment_date": get_future_slot()[0].date().isoformat(),
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Doctor not found or inactive."
    )

def test_non_working_day_returns_no_available_slots(
    api_client,
    clinic_setup,
):
    monday, _ = get_future_slot()
    sunday = monday + timedelta(days=6)

    response = api_client.get(
        "/api/v1/appointments/availability",
        params={
            "doctor_id": str(clinic_setup["doctor"].id),
            "appointment_date": sunday.date().isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json() == []


def test_overlapping_schedules_do_not_return_overlapping_slots(
    api_client,
    clinic_setup,
    db_session,
):
    from datetime import time
    from app.models.clinic.doctor_schedule import DoctorSchedule

    start_at, _ = get_future_slot()

    overlapping_schedule = DoctorSchedule(
        doctor_id=clinic_setup["doctor"].id,
        weekday=start_at.weekday(),
        start_time=time(10, 0),
        end_time=time(12, 0),
        is_active=True,
    )

    db_session.add(overlapping_schedule)
    db_session.flush()

    response = api_client.get(
        "/api/v1/appointments/availability",
        params={
            "doctor_id": str(clinic_setup["doctor"].id),
            "appointment_date": start_at.date().isoformat(),
        },
    )

    assert response.status_code == 200, response.text

    slots = response.json()

    assert len(slots) == 16

    for current, following in zip(slots, slots[1:]):
        assert current["end_at"] <= following["start_at"]


def test_patient_can_start_booking_workflow(
    api_client,
    clinic_setup,
    db_session,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    app.state.receptionist_graph = build_receptionist_graph(
        checkpointer=InMemorySaver(),
        session_factory=test_session_factory,
    )

    start_at, end_at = get_future_slot()

    response = api_client.post(
        "/api/v1/appointments/workflows/booking",
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert response.status_code == 202

    data = response.json()

    assert data["thread_id"]
    assert data["confirmation_status"] == "pending"
    assert data["requires_confirmation"] is True
    assert data["response"]


def test_booking_workflow_requires_authentication(
    api_client,
    clinic_setup,
):
    original_override = app.dependency_overrides.pop(
        get_current_user,
        None,
    )

    try:
        response = api_client.post(
            "/api/v1/appointments/workflows/booking",
            json={
                "doctor_id": str(clinic_setup["doctor"].id),
                "start_at": "2027-01-04T10:00:00+05:30",
                "end_at": "2027-01-04T10:30:00+05:30",
            },
        )

        assert response.status_code == 401

    finally:
        if original_override is not None:
            app.dependency_overrides[get_current_user] = (
                original_override
            )

 
def test_patient_can_confirm_booking_workflow(
    api_client,
    clinic_setup,
    db_session,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    app.state.receptionist_graph = build_receptionist_graph(
        checkpointer=InMemorySaver(),
        session_factory=test_session_factory,
    )

    start_at, end_at = get_future_slot()

    start_response = api_client.post(
        "/api/v1/appointments/workflows/booking",
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert start_response.status_code == 202

    thread_id = start_response.json()["thread_id"]

    confirmation_response = api_client.post(
        f"/api/v1/appointments/workflows/{thread_id}/confirmation",
        json={"confirmed": True},
    )

    assert confirmation_response.status_code == 200

    data = confirmation_response.json() 

    assert data["thread_id"] == thread_id
    assert data["confirmation_status"] == "confirmed"
    assert data["appointment_created"] is True
    assert data["appointment_id"]
    assert data["response"]

def test_patient_can_start_rescheduling_workflow(
    api_client,
    clinic_setup,
    db_session,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    app.state.receptionist_graph = build_receptionist_graph(
        checkpointer=InMemorySaver(),
        session_factory=test_session_factory,
    )

    # Create an existing appointment.
    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={"Idempotency-Key": "api-test-reschedule-workflow-001"},
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201

    appointment_id = booking_response.json()["id"]

    # Propose a new appointment slot.
    new_start_at = start_at + timedelta(days=7)
    new_end_at = end_at + timedelta(days=7)

    response = api_client.post(
        f"/api/v1/appointments/workflows/rescheduling/{appointment_id}",
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": new_start_at.isoformat(),
            "end_at": new_end_at.isoformat(),
        },
    )

    assert response.status_code == 202

    data = response.json()

    assert data["thread_id"]
    assert data["confirmation_status"] == "pending"
    assert data["requires_confirmation"] is True
    assert data["response"]

def test_rescheduling_workflow_requires_authentication(
    api_client,
    clinic_setup,
):
    original_override = app.dependency_overrides.pop(
        get_current_user,
        None,
    )

    try:
        response = api_client.post(
            f"/api/v1/appointments/workflows/rescheduling/{uuid4()}",
            json={
                "doctor_id": str(clinic_setup["doctor"].id),
                "start_at": "2027-01-04T10:00:00+05:30",
                "end_at": "2027-01-04T10:30:00+05:30",
            },
        )

        assert response.status_code == 401

    finally:
        if original_override is not None:
            app.dependency_overrides[get_current_user] = (
                original_override
            )

@pytest.mark.parametrize(
    ("confirmed", "expected_status"),
    [
        (True, "confirmed"),
        (False, "rejected"),
    ],
)
def test_patient_can_confirm_or_reject_rescheduling_workflow(
    api_client,
    clinic_setup,
    db_session,
    confirmed,
    expected_status,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    app.state.receptionist_graph = build_receptionist_graph(
        checkpointer=InMemorySaver(),
        session_factory=test_session_factory,
    )

    # Create an existing appointment.
    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={
            "Idempotency-Key": "api-test-reschedule-confirm-001"
        },
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201

    appointment_id = booking_response.json()["id"]

    # Start rescheduling workflow.
    new_start_at = start_at + timedelta(days=7)
    new_end_at = end_at + timedelta(days=7)

    start_response = api_client.post(
        f"/api/v1/appointments/workflows/rescheduling/{appointment_id}",
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": new_start_at.isoformat(),
            "end_at": new_end_at.isoformat(),
        },
    )

    assert start_response.status_code == 202

    thread_id = start_response.json()["thread_id"]

    # Confirm or reject the proposed rescheduling.
    confirmation_response = api_client.post(
        f"/api/v1/appointments/workflows/{thread_id}/confirmation",
        json={"confirmed": confirmed},
    )

    assert confirmation_response.status_code == 200

    data = confirmation_response.json()

    assert data["thread_id"] == thread_id
    assert data["confirmation_status"] == expected_status
    assert data["response"]

        # Verify the appointment in the database.
    appointment = db_session.get(
        Appointment,
        UUID(appointment_id),
    )

    assert appointment is not None

    if confirmed:
        assert appointment.start_at == new_start_at.astimezone(
            timezone.utc
        )
        assert appointment.end_at == new_end_at.astimezone(
            timezone.utc
        )
    else:
        assert appointment.start_at == start_at.astimezone(
            timezone.utc
        )
        assert appointment.end_at == end_at.astimezone(
            timezone.utc
        )

def test_patient_cannot_reschedule_another_patients_appointment(
    api_client,
    clinic_setup,
    db_session,
):
    from app.models.users.user import User
    from app.api.v1.dependencies import get_current_user
    from app.main import app
    
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    app.state.receptionist_graph = build_receptionist_graph(
        checkpointer=InMemorySaver(),
        session_factory=test_session_factory,
    )

    # Create an appointment owned by the currently authenticated patient.
    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={
            "Idempotency-Key": "api-test-reschedule-ownership-001"
        },
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201

    appointment_id = booking_response.json()["id"]

    # Create another patient.
    another_patient = User(
        clinic_id=clinic_setup["clinic"].id,
        full_name="Another Patient",
        email="another-reschedule-patient@example.com",
        password_hash="test-only-password-hash",
        role="patient",
        is_active=True,
    )

    db_session.add(another_patient)
    db_session.flush()

    original_override = app.dependency_overrides[get_current_user]

    # Authenticate as the other patient.
    app.dependency_overrides[get_current_user] = (
        lambda: another_patient
    )

    try:
        new_start_at = start_at + timedelta(days=7)
        new_end_at = end_at + timedelta(days=7)

        response = api_client.post(
            f"/api/v1/appointments/workflows/rescheduling/{appointment_id}",
            json={
                "doctor_id": str(clinic_setup["doctor"].id),
                "start_at": new_start_at.isoformat(),
                "end_at": new_end_at.isoformat(),
            },
        )

        print("STATUS:", response.status_code)
        print("RESPONSE:", response.text)
        assert response.status_code == 404

    finally:
        app.dependency_overrides[get_current_user] = original_override


def test_patient_from_another_clinic_cannot_cancel_appointment(
    api_client, clinic_setup, db_session
):
    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={"Idempotency-Key": "cross-clinic-cancel-001"},
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201
    appointment_id = booking_response.json()["id"]

    other_clinic = Clinic(
        name="Other Dental Clinic",
        slug=f"other-{uuid4().hex[:8]}",
        timezone="Asia/Kolkata",
        is_active=True,
    )
    db_session.add(other_clinic)
    db_session.flush()

    other_patient = User(
        clinic_id=other_clinic.id,
        full_name="Other Clinic Patient",
        email="other-cancel@example.com",
        password_hash="test-only-password-hash",
        role="patient",
        is_active=True,
    )
    db_session.add(other_patient)
    db_session.flush()

    original_override = app.dependency_overrides[get_current_user]
    app.dependency_overrides[get_current_user] = lambda: other_patient

    try:
        response = api_client.patch(
            f"/api/v1/appointments/{appointment_id}/cancel"
        )
        assert response.status_code == 404
    finally:
        app.dependency_overrides[get_current_user] = original_override


def test_patient_from_another_clinic_cannot_reschedule_appointment(
    api_client, clinic_setup, db_session
):
    start_at, end_at = get_future_slot()

    booking_response = api_client.post(
        "/api/v1/appointments/",
        headers={"Idempotency-Key": "cross-clinic-reschedule-001"},
        json={
            "doctor_id": str(clinic_setup["doctor"].id),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    assert booking_response.status_code == 201
    appointment_id = booking_response.json()["id"]

    other_clinic = Clinic(
        name="Other Dental Clinic",
        slug=f"other-{uuid4().hex[:8]}",
        timezone="Asia/Kolkata",
        is_active=True,
    )
    db_session.add(other_clinic)
    db_session.flush()

    other_patient = User(
        clinic_id=other_clinic.id,
        full_name="Other Clinic Patient",
        email="other-reschedule@example.com",
        password_hash="test-only-password-hash",
        role="patient",
        is_active=True,
    )
    db_session.add(other_patient)
    db_session.flush()

    original_override = app.dependency_overrides[get_current_user]
    app.dependency_overrides[get_current_user] = lambda: other_patient

    try:
        new_start = start_at + timedelta(days=7)
        new_end = end_at + timedelta(days=7)

        response = api_client.patch(
            f"/api/v1/appointments/{appointment_id}/reschedule",
            json={
                "doctor_id": str(clinic_setup["doctor"].id),
                "start_at": new_start.isoformat(),
                "end_at": new_end.isoformat(),
            },
        )
        assert response.status_code == 404
    finally:
        app.dependency_overrides[get_current_user] = original_override
