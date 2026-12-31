from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy.orm import Session

from app.agent.graph import build_receptionist_graph
from app.agent.nodes import execute_booking
from app.api.v1.chat import _build_chat_thread_id, router as chat_router
from app.api.v1.dependencies import require_patient
from app.models.appointments.appointment import Appointment
from app.models.clinic.clinic import Clinic
from app.models.users.user import User


def _next_working_day_ist(days_ahead: int = 3) -> datetime:
    clinic_tz = timezone(timedelta(hours=5, minutes=30))
    candidate = (datetime.now(clinic_tz) + timedelta(days=days_ahead)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )
    if candidate.weekday() == 6:
        candidate += timedelta(days=1)
    return candidate


def _make_savepoint_session_factory(db_session):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    return test_session_factory


def _build_test_client(graph, current_user_holder):
    app = FastAPI()
    app.state.receptionist_graph = graph
    app.state.mcp_client = object()
    app.include_router(chat_router, prefix="/api/v1")

    def override_require_patient():
        return current_user_holder["user"]

    app.dependency_overrides[require_patient] = override_require_patient
    return TestClient(app)


def _start_pending_booking_via_chat(
    db_session,
    clinic_setup,
    current_user_holder,
    start_at: datetime,
):
    session_factory = _make_savepoint_session_factory(db_session)
    classify_mock = MagicMock(
        return_value={
            "intent": "book_appointment",
            "doctor_name": clinic_setup["doctor"].full_name,
            "appointment_start_at": start_at.isoformat(),
            "error": None,
        }
    )

    with (
        patch("app.agent.graph.classify_intent", classify_mock),
        patch("app.agent.nodes.SessionLocal", session_factory),
    ):
        graph = build_receptionist_graph(
            checkpointer=InMemorySaver(),
            session_factory=session_factory,
        )
        client = _build_test_client(graph, current_user_holder)
        res = client.post(
            "/api/v1/chat/",
            json={"message": "Please book an appointment with Test Doctor."},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["requires_confirmation"] is True
    assert body["confirmation_status"] == "pending"
    assert body["workflow_action"] == "start_booking"
    assert body["interrupted"] is True
    assert body["appointment_created"] is False

    thread_id = _build_chat_thread_id(
        clinic_setup["clinic"].id,
        clinic_setup["patient"].id,
        body["conversation_id"],
    )
    snapshot = graph.get_state({"configurable": {"thread_id": thread_id}})
    assert snapshot.next == ("request_booking_confirmation",)
    assert snapshot.values.get("idempotency_key")
    assert snapshot.values.get("slot_available") is True

    return client, graph, body, thread_id, snapshot.values["idempotency_key"], classify_mock


def test_chat_confirm_resumes_original_thread_and_creates_one_appointment(
    db_session,
    clinic_setup,
):
    start_at = _next_working_day_ist(3)
    holder = {"user": clinic_setup["patient"]}

    client, graph, start_body, thread_id, idempotency_key, classify_mock = (
        _start_pending_booking_via_chat(db_session, clinic_setup, holder, start_at)
    )

    # Zero appointments must exist before confirmation.
    assert (
        db_session.query(Appointment)
        .filter(Appointment.patient_id == clinic_setup["patient"].id)
        .count()
        == 0
    )

    confirm_res = client.post(
        "/api/v1/chat/confirmation",
        json={
            "conversation_id": start_body["conversation_id"],
            "confirmed": True,
        },
    )

    assert confirm_res.status_code == 200
    confirm_body = confirm_res.json()
    assert confirm_body["conversation_id"] == start_body["conversation_id"]
    assert confirm_body["confirmation_status"] == "confirmed"
    assert confirm_body["requires_confirmation"] is False
    assert confirm_body["interrupted"] is False
    assert confirm_body["appointment_created"] is True

    # Must have resumed the interrupted thread instead of re-classifying intent.
    assert classify_mock.call_count == 1

    # Idempotency key must be preserved in the checkpoint.
    post_snapshot = graph.get_state({"configurable": {"thread_id": thread_id}})
    assert post_snapshot.values["idempotency_key"] == idempotency_key

    assert (
        db_session.query(Appointment)
        .filter(Appointment.patient_id == clinic_setup["patient"].id)
        .count()
        == 1
    )


def test_chat_decline_resumes_without_creating_appointment(
    db_session,
    clinic_setup,
):
    start_at = _next_working_day_ist(3)
    holder = {"user": clinic_setup["patient"]}

    client, _graph, start_body, _thread_id, _key, classify_mock = (
        _start_pending_booking_via_chat(db_session, clinic_setup, holder, start_at)
    )

    decline_res = client.post(
        "/api/v1/chat/confirmation",
        json={
            "conversation_id": start_body["conversation_id"],
            "confirmed": False,
        },
    )

    assert decline_res.status_code == 200
    body = decline_res.json()
    assert body["confirmation_status"] == "rejected"
    assert body["requires_confirmation"] is False
    assert body["interrupted"] is False
    assert body["appointment_created"] is False
    assert classify_mock.call_count == 1

    assert (
        db_session.query(Appointment)
        .filter(Appointment.patient_id == clinic_setup["patient"].id)
        .count()
        == 0
    )


def test_chat_confirmation_rejects_wrong_user(db_session, clinic_setup):
    start_at = _next_working_day_ist(4)
    holder = {"user": clinic_setup["patient"]}

    client, _graph, start_body, _thread_id, _key, _mock = (
        _start_pending_booking_via_chat(db_session, clinic_setup, holder, start_at)
    )

    other_patient = User(
        clinic_id=clinic_setup["clinic"].id,
        full_name="Other Patient",
        email=f"other-{uuid4().hex[:8]}@example.com",
        password_hash="test-only-password-hash",
        role="patient",
        is_active=True,
    )
    db_session.add(other_patient)
    db_session.flush()

    holder["user"] = other_patient
    res = client.post(
        "/api/v1/chat/confirmation",
        json={
            "conversation_id": start_body["conversation_id"],
            "confirmed": True,
        },
    )

    assert res.status_code == 404
    assert (
        db_session.query(Appointment)
        .filter(Appointment.patient_id == clinic_setup["patient"].id)
        .count()
        == 0
    )


def test_chat_confirmation_rejects_wrong_clinic(db_session, clinic_setup):
    start_at = _next_working_day_ist(4)
    holder = {"user": clinic_setup["patient"]}

    client, _graph, start_body, _thread_id, _key, _mock = (
        _start_pending_booking_via_chat(db_session, clinic_setup, holder, start_at)
    )

    other_clinic = Clinic(
        name="Other Clinic",
        slug=f"other-clinic-{uuid4().hex[:8]}",
        timezone="Asia/Kolkata",
        is_active=True,
    )
    db_session.add(other_clinic)
    db_session.flush()

    other_clinic_patient = User(
        clinic_id=other_clinic.id,
        full_name="External Patient",
        email=f"ext-{uuid4().hex[:8]}@example.com",
        password_hash="test-only-password-hash",
        role="patient",
        is_active=True,
    )
    db_session.add(other_clinic_patient)
    db_session.flush()

    holder["user"] = other_clinic_patient
    res = client.post(
        "/api/v1/chat/confirmation",
        json={
            "conversation_id": start_body["conversation_id"],
            "confirmed": True,
        },
    )

    assert res.status_code == 404
    assert (
        db_session.query(Appointment)
        .filter(Appointment.patient_id == clinic_setup["patient"].id)
        .count()
        == 0
    )


def test_chat_confirmation_rejects_missing_or_stale_interrupt(
    db_session,
    clinic_setup,
):
    start_at = _next_working_day_ist(5)
    holder = {"user": clinic_setup["patient"]}

    client, _graph, start_body, _thread_id, _key, _mock = (
        _start_pending_booking_via_chat(db_session, clinic_setup, holder, start_at)
    )

    # Unknown conversation ID -> 404
    missing_res = client.post(
        "/api/v1/chat/confirmation",
        json={
            "conversation_id": str(uuid4()),
            "confirmed": True,
        },
    )
    assert missing_res.status_code == 404

    # Consume interrupt by declining -> subsequent confirmation is stale -> 409
    first = client.post(
        "/api/v1/chat/confirmation",
        json={
            "conversation_id": start_body["conversation_id"],
            "confirmed": False,
        },
    )
    assert first.status_code == 200

    stale = client.post(
        "/api/v1/chat/confirmation",
        json={
            "conversation_id": start_body["conversation_id"],
            "confirmed": True,
        },
    )
    assert stale.status_code == 409
    assert (
        db_session.query(Appointment)
        .filter(Appointment.patient_id == clinic_setup["patient"].id)
        .count()
        == 0
    )


def test_chat_confirmation_repeat_does_not_create_duplicate_appointment(
    db_session,
    clinic_setup,
):
    start_at = _next_working_day_ist(5)
    holder = {"user": clinic_setup["patient"]}

    client, graph, start_body, thread_id, idempotency_key, _mock = (
        _start_pending_booking_via_chat(db_session, clinic_setup, holder, start_at)
    )

    first = client.post(
        "/api/v1/chat/confirmation",
        json={
            "conversation_id": start_body["conversation_id"],
            "confirmed": True,
        },
    )
    assert first.status_code == 200
    assert first.json()["appointment_created"] is True

    second = client.post(
        "/api/v1/chat/confirmation",
        json={
            "conversation_id": start_body["conversation_id"],
            "confirmed": True,
        },
    )
    assert second.status_code == 409

    # Even re-executing execute_booking directly with the same checkpointed idempotency_key
    # must reuse the completed idempotency record and leave only 1 appointment.
    snapshot = graph.get_state({"configurable": {"thread_id": thread_id}})
    replay = execute_booking(
        {
            **snapshot.values,
            "confirmation_status": "confirmed",
            "idempotency_key": idempotency_key,
        },
        session_factory=_make_savepoint_session_factory(db_session),
    )
    assert replay["appointment_created"] is True
    assert replay["appointment_id"] == snapshot.values["appointment_id"]

    assert (
        db_session.query(Appointment)
        .filter(Appointment.patient_id == clinic_setup["patient"].id)
        .count()
        == 1
    )


def test_chat_confirmation_handles_missing_idempotency_key_safely(
    db_session,
    clinic_setup,
):
    start_at = _next_working_day_ist(6)
    holder = {"user": clinic_setup["patient"]}

    client, graph, start_body, thread_id, _key, _mock = (
        _start_pending_booking_via_chat(db_session, clinic_setup, holder, start_at)
    )

    # Simulate a corrupted checkpoint missing idempotency_key.
    graph.update_state(
        {"configurable": {"thread_id": thread_id}},
        {"idempotency_key": None},
    )

    res = client.post(
        "/api/v1/chat/confirmation",
        json={
            "conversation_id": start_body["conversation_id"],
            "confirmed": True,
        },
    )
    assert res.status_code == 409
    detail = res.json()["detail"].lower()
    assert "idempotency" in detail or "not awaiting confirmation" in detail

    # Defense-in-depth check on execute_booking directly.
    direct = execute_booking(
        {
            "confirmation_status": "confirmed",
            "user_id": str(clinic_setup["patient"].id),
            "clinic_id": str(clinic_setup["clinic"].id),
            "idempotency_key": None,
            "tool_result": {
                "booking_request": {
                    "doctor_id": str(clinic_setup["doctor"].id),
                    "start_at": start_at.isoformat(),
                    "end_at": (start_at + timedelta(minutes=30)).isoformat(),
                }
            },
        },
        session_factory=_make_savepoint_session_factory(db_session),
    )
    assert direct["appointment_created"] is False
    assert direct["error"] == "Incomplete booking workflow state."

    assert (
        db_session.query(Appointment)
        .filter(Appointment.patient_id == clinic_setup["patient"].id)
        .count()
        == 0
    )


def test_execute_booking_rejects_unverified_patient(clinic_setup):
    db = MagicMock()
    db.scalar.return_value = None
    session_factory = MagicMock(return_value=db)

    state = {
        "confirmation_status": "confirmed",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "idempotency_key": str(uuid4()),
        "tool_result": {
            "booking_request": {
                "doctor_id": str(clinic_setup["doctor"].id),
                "start_at": datetime.now(timezone.utc).isoformat(),
                "end_at": (
                    datetime.now(timezone.utc) + timedelta(minutes=30)
                ).isoformat(),
            }
        },
    }

    result = execute_booking(state, session_factory=session_factory)

    assert result["appointment_created"] is False
    assert result["confirmation_status"] == "failed"
    assert result["error"] == (
        "Patient authentication or clinic validation failed."
    )

    db.close.assert_called_once()

def test_execute_booking_handles_http_exception(clinic_setup):
    db = MagicMock()
    db.scalar.return_value = clinic_setup["patient"]
    session_factory = MagicMock(return_value=db)

    start_at = datetime.now(timezone.utc) + timedelta(days=2)
    end_at = start_at + timedelta(minutes=30)

    state = {
        "confirmation_status": "confirmed",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "idempotency_key": str(uuid4()),
        "tool_result": {
            "booking_request": {
                "doctor_id": str(clinic_setup["doctor"].id),
                "start_at": start_at.isoformat(),
                "end_at": end_at.isoformat(),
            }
        },
    }

    create_mock = MagicMock(
        side_effect=HTTPException(
            status_code=409,
            detail="Requested appointment slot is unavailable.",
        )
    )

    with patch(
        "app.agent.nodes.create_appointment",
        create_mock,
    ):
        result = execute_booking(
            state,
            session_factory=session_factory,
        )

    assert create_mock.called
    assert create_mock.call_count == 1
    assert result["appointment_created"] is False
    assert result["confirmation_status"] == "failed"
    assert result["error"] == "Requested appointment slot is unavailable."
    assert result["response"] == result["error"]

    db.close.assert_called_once()
def test_execute_booking_handles_unexpected_exception(clinic_setup):
    db = MagicMock()
    db.scalar.return_value = clinic_setup["patient"]
    session_factory = MagicMock(return_value=db)

    start_at = datetime.now(timezone.utc) + timedelta(days=2)
    end_at = start_at + timedelta(minutes=30)

    state = {
        "confirmation_status": "confirmed",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "idempotency_key": str(uuid4()),
        "tool_result": {
            "booking_request": {
                "doctor_id": str(clinic_setup["doctor"].id),
                "start_at": start_at.isoformat(),
                "end_at": end_at.isoformat(),
            }
        },
    }

    create_mock = MagicMock(
        side_effect=RuntimeError("Simulated database failure")
    )

    with patch(
        "app.agent.nodes.create_appointment",
        create_mock,
    ):
        result = execute_booking(
            state,
            session_factory=session_factory,
        )

    assert create_mock.called
    assert create_mock.call_count == 1
    assert result["appointment_created"] is False
    assert result["confirmation_status"] == "failed"
    assert result["error"] == "Unexpected booking execution error."
    assert "unexpected error" in result["response"].lower()

    db.close.assert_called_once()