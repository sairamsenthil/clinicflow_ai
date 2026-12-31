
import pytest
from fastmcp import Client
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
from app.agent.nodes import (
    # Keep your existing imports
    prepare_cancellation_confirmation,
    prepare_rescheduling_confirmation,
    validate_requested_slot,
)
from types import SimpleNamespace
from app.agent.nodes import classify_intent
from langgraph.types import Command

from app.models.appointments.appointment import Appointment
from app.agent.nodes import clinic_information_response
from app.mcp_server.server import create_mcp_server

from unittest.mock import patch
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.graph import build_receptionist_graph

@pytest.mark.asyncio
async def test_clinic_information_node_without_clinic_context():
    state = {
        "user_message": "Tell me about the clinic",
        "clinic_id": None,
    }

    result = await clinic_information_response(
        state=state,
        runtime=None,
    )

    assert result["error"] is not None
    assert "clinic" in result["response"].lower()


@pytest.mark.asyncio
async def test_clinic_information_node_without_mcp_client(clinic_setup):
    from unittest.mock import MagicMock

    state = {
        "user_message": "Tell me about the clinic",
        "clinic_id": str(clinic_setup["clinic"].id),
    }

    runtime = MagicMock()
    runtime.context = {}

    result = await clinic_information_response(
        state=state,
        runtime=runtime,
    )

    assert result["error"] is not None
    assert "unavailable" in result["response"].lower()


@pytest.mark.asyncio
async def test_clinic_information_node_with_real_mcp_client(
    db_session,
    clinic_setup,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    test_mcp = create_mcp_server(
        session_factory=test_session_factory,
    )

    async with Client(test_mcp) as client:
        state = {
            "user_message": "Tell me about the clinic",
            "clinic_id": str(clinic_setup["clinic"].id),
        }

        runtime = type(
            "TestRuntime",
            (),
            {"context": {"mcp_client": client}},
        )()

        result = await clinic_information_response(
            state=state,
            runtime=runtime,
        )

    assert result["error"] is None
    assert "Test Dental Clinic" in result["response"]
    assert result["tool_result"]["name"] == "Test Dental Clinic"


@pytest.mark.asyncio
async def test_clinic_specialisations_node_with_real_mcp_client(
    db_session,
    clinic_setup,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    test_mcp = create_mcp_server(
        session_factory=test_session_factory,
    )

    async with Client(test_mcp) as client:
        state = {
            "user_message": "What specialisations are available?",
            "clinic_id": str(clinic_setup["clinic"].id),
        }

        runtime = type(
            "TestRuntime",
            (),
            {"context": {"mcp_client": client}},
        )()

        result = await clinic_information_response(
            state=state,
            runtime=runtime,
        )

    assert result["error"] is None
    assert len(result["tool_result"]["specialisations"]) == 1
    assert result["tool_result"]["specialisations"][0]["name"] == "General Dentistry"


@pytest.mark.asyncio
async def test_clinic_holidays_node_with_real_mcp_client(
    db_session,
    clinic_setup,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    test_mcp = create_mcp_server(
        session_factory=test_session_factory,
    )

    async with Client(test_mcp) as client:
        state = {
            "user_message": "Are there any clinic holidays?",
            "clinic_id": str(clinic_setup["clinic"].id),
        }

        runtime = type(
            "TestRuntime",
            (),
            {"context": {"mcp_client": client}},
        )()

        result = await clinic_information_response(
            state=state,
            runtime=runtime,
        )

    assert result["error"] is None
    assert "holidays" in result["tool_result"]
    assert isinstance(result["tool_result"]["holidays"], list)

@pytest.mark.asyncio
async def test_full_graph_routes_clinic_information_through_mcp(
    db_session,
    clinic_setup,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    test_mcp = create_mcp_server(
        session_factory=test_session_factory,
    )

    async with Client(test_mcp) as client:
        # graph = build_receptionist_graph(
        #     checkpointer=InMemorySaver(),
        # )

        initial_state = {
            "messages": [],
            "user_message": "Tell me about the clinic",
            "intent": "unknown",
            "user_id": str(clinic_setup["patient"].id),
            "clinic_id": str(clinic_setup["clinic"].id),
            "user_role": "patient",
            "specialisation_name": None,
            "doctor_name": None,
            "doctor_id": None,
            "appointment_date": None,
            "appointment_start_at": None,
            "appointment_end_at": None,
            "idempotency_key": None,
            "appointment_id": None,
            "tool_result": None,
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "workflow_action": None,
            "response": "",
            "error": None,
            "appointment_created": False,
        }

        with patch(
    "app.agent.graph.classify_intent",
    return_value={
        "intent": "clinic_information",
        "error": None,
    },
        ):
            graph = build_receptionist_graph(
                checkpointer=InMemorySaver(),
            )

            result = await graph.ainvoke(
                initial_state,
                context={"mcp_client": client},
                config={
                    "configurable": {
                        "thread_id": "clinic-mcp-integration-test",
                    }
                },
            )

    assert result["intent"] == "clinic_information"
    assert result["error"] is None
    assert result["tool_result"]["name"] == "Test Dental Clinic"
    assert "Test Dental Clinic" in result["response"]

@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("confirmed", "expected_status"),
    [
        (True, "cancelled"),
        (False, "confirmed"),
    ],
)
async def test_cancellation_workflow_confirmation(
    db_session,
    clinic_setup,
    confirmed,
    expected_status,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    # Create a future appointment for the test patient.
    start_at = datetime.now(timezone.utc) + timedelta(days=2)
    start_at = start_at.replace(hour=10, minute=0, second=0, microsecond=0)
    end_at = start_at + timedelta(minutes=30)

    appointment = Appointment(
        clinic_id=clinic_setup["clinic"].id,
        patient_id=clinic_setup["patient"].id,
        doctor_id=clinic_setup["doctor"].id,
        start_at=start_at,
        end_at=end_at,
        status="confirmed",
    )

    db_session.add(appointment)
    db_session.flush()

    appointment_id = appointment.id

    graph = build_receptionist_graph(
        checkpointer=InMemorySaver(),
        session_factory=test_session_factory,
    )

    initial_state = {
        "messages": [],
        "user_message": "Cancel my appointment",
        "intent": "cancel_appointment",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "user_role": "patient",
        "specialisation_name": None,
        "doctor_name": None,
        "doctor_id": None,
        "appointment_date": None,
        "appointment_start_at": None,
        "appointment_end_at": None,
        "idempotency_key": None,
        "appointment_id": str(appointment_id),
        "tool_result": None,
        "requires_confirmation": False,
        "confirmation_status": "not_required",
        "workflow_action": "start_cancellation",
        "response": "",
        "error": None,
        "appointment_created": False,
    }

    config = {
        "configurable": {
            "thread_id": f"cancellation-test-{appointment_id}",
        }
    }

    with patch(
        "app.agent.graph.classify_intent",
        return_value={
            "intent": "cancel_appointment",
            "error": None,
        },
    ):
        # Start cancellation and reach the confirmation interrupt.
        result = await graph.ainvoke(
            initial_state,
            config=config,
            context={"mcp_client": None},
        )

        assert result["confirmation_status"] == "pending"
        assert result["requires_confirmation"] is True
        assert result.get("__interrupt__")

        # Resume the graph with the patient's decision.
        result = await graph.ainvoke(
            Command(resume=confirmed),
            config=config,
            context={"mcp_client": None},
        )

    db_session.refresh(appointment)

    assert appointment.status == expected_status

    if confirmed:
        assert result["confirmation_status"] == "confirmed"
        assert "cancel" in result["response"].lower()
    else:
        assert result["confirmation_status"] == "rejected"
        assert appointment.status == "confirmed"

@pytest.mark.asyncio
async def test_cannot_cancel_another_patients_appointment(
    db_session,
    clinic_setup,
):
    from app.models.users.user import User

    other_patient = User(
        clinic_id=clinic_setup["clinic"].id,
        full_name="Another Patient",
        email="another-patient@example.com",
        password_hash="test-only-password-hash",
        role="patient",
        is_active=True,
    )
    db_session.add(other_patient)
    db_session.flush()

    start_at = datetime.now(timezone.utc) + timedelta(days=2)
    start_at = start_at.replace(hour=10, minute=0, second=0, microsecond=0)

    appointment = Appointment(
        clinic_id=clinic_setup["clinic"].id,
        patient_id=other_patient.id,
        doctor_id=clinic_setup["doctor"].id,
        start_at=start_at,
        end_at=start_at + timedelta(minutes=30),
        status="confirmed",
    )
    db_session.add(appointment)
    db_session.flush()

    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    state = {
        "user_role": "patient",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "appointment_id": str(appointment.id),
    }

    result = prepare_cancellation_confirmation(
        state,
        session_factory=test_session_factory,
    )

    assert result["error"] == "Appointment not found."
    assert result["requires_confirmation"] is False

def test_cannot_reschedule_another_patients_appointment(
    db_session,
    clinic_setup,
):
    from app.models.users.user import User

    other_patient = User(
        clinic_id=clinic_setup["clinic"].id,
        full_name="Another Patient",
        email="another-patient@example.com",
        password_hash="test-only-password-hash",
        role="patient",
        is_active=True,
    )
    db_session.add(other_patient)
    db_session.flush()

    old_start_at = datetime.now(timezone.utc) + timedelta(days=2)
    old_start_at = old_start_at.replace(
        hour=10, minute=0, second=0, microsecond=0
    )

    appointment = Appointment(
        clinic_id=clinic_setup["clinic"].id,
        patient_id=other_patient.id,
        doctor_id=clinic_setup["doctor"].id,
        start_at=old_start_at,
        end_at=old_start_at + timedelta(minutes=30),
        status="confirmed",
    )
    db_session.add(appointment)
    db_session.flush()

    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    new_start_at = datetime.now(
        timezone(timedelta(hours=5, minutes=30))
    ) + timedelta(days=7)
    new_start_at = new_start_at.replace(
        hour=11, minute=0, second=0, microsecond=0
    )

    state = {
        "user_role": "patient",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "appointment_id": str(appointment.id),
        "doctor_id": str(clinic_setup["doctor"].id),
        "appointment_start_at": new_start_at.isoformat(),
        "appointment_end_at": (
            new_start_at + timedelta(minutes=30)
        ).isoformat(),
    }

    result = prepare_rescheduling_confirmation(
        state,
        session_factory=test_session_factory,
    )

    assert result["error"] == "Appointment not found."
    assert result["requires_confirmation"] is False

@pytest.mark.asyncio

async def test_cannot_cancel_already_cancelled_appointment(
    db_session,
    clinic_setup,
):
    start_at = datetime.now(timezone.utc) + timedelta(days=2)
    start_at = start_at.replace(hour=10, minute=0, second=0, microsecond=0)

    appointment = Appointment(
        clinic_id=clinic_setup["clinic"].id,
        patient_id=clinic_setup["patient"].id,
        doctor_id=clinic_setup["doctor"].id,
        start_at=start_at,
        end_at=start_at + timedelta(minutes=30),
        status="cancelled",
    )
    db_session.add(appointment)
    db_session.flush()

    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    state = {
        "user_role": "patient",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "appointment_id": str(appointment.id),
    }

    result = prepare_cancellation_confirmation(
        state,
        session_factory=test_session_factory,
    )

    assert result["error"] == "Appointment cannot be cancelled."
    assert result["requires_confirmation"] is False

# @pytest.mark.asyncio
# @pytest.mark.parametrize(
#     ("confirmed", "expected_status"),
#     [
#         (True, "confirmed"),
#         (False, "confirmed"),
#     ],
# )

def test_cannot_reschedule_already_cancelled_appointment(
    db_session,
    clinic_setup,
):
    start_at = datetime.now(timezone.utc) + timedelta(days=2)
    start_at = start_at.replace(
        hour=10, minute=0, second=0, microsecond=0
    )

    appointment = Appointment(
        clinic_id=clinic_setup["clinic"].id,
        patient_id=clinic_setup["patient"].id,
        doctor_id=clinic_setup["doctor"].id,
        start_at=start_at,
        end_at=start_at + timedelta(minutes=30),
        status="cancelled",
    )
    db_session.add(appointment)
    db_session.flush()

    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    new_start_at = datetime.now(
        timezone(timedelta(hours=5, minutes=30))
    ) + timedelta(days=7)
    new_start_at = new_start_at.replace(
        hour=11, minute=0, second=0, microsecond=0
    )

    state = {
        "user_role": "patient",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "appointment_id": str(appointment.id),
        "doctor_id": str(clinic_setup["doctor"].id),
        "appointment_start_at": new_start_at.isoformat(),
        "appointment_end_at": (
            new_start_at + timedelta(minutes=30)
        ).isoformat(),
    }

    result = prepare_rescheduling_confirmation(
        state,
        session_factory=test_session_factory,
    )

    assert result["error"] == "Appointment is not active."
    assert result["requires_confirmation"] is False

@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("confirmed", "expected_status"),
    [
        (True, "confirmed"),
        (False, "confirmed"),
    ],
)
async def test_rescheduling_workflow_confirmation(
    db_session,
    clinic_setup,
    confirmed,
    expected_status,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    # Use the clinic's local timezone for valid appointment slots.
    clinic_timezone = timezone(timedelta(hours=5, minutes=30))

    old_start_at = (
        datetime.now(clinic_timezone) + timedelta(days=2)
    ).replace(hour=10, minute=0, second=0, microsecond=0)
    old_end_at = old_start_at + timedelta(minutes=30)

    new_start_at = (
        datetime.now(clinic_timezone) + timedelta(days=7)
    ).replace(hour=11, minute=0, second=0, microsecond=0)
    new_end_at = new_start_at + timedelta(minutes=30)

    appointment = Appointment(
        clinic_id=clinic_setup["clinic"].id,
        patient_id=clinic_setup["patient"].id,
        doctor_id=clinic_setup["doctor"].id,
        start_at=old_start_at,
        end_at=old_end_at,
        status="confirmed",
    )

    db_session.add(appointment)
    db_session.flush()

    appointment_id = appointment.id

    graph = build_receptionist_graph(
        checkpointer=InMemorySaver(),
        session_factory=test_session_factory,
    )

    initial_state = {
        "messages": [],
        "user_message": "Reschedule my appointment",
        "intent": "reschedule_appointment",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "user_role": "patient",
        "specialisation_name": None,
        "doctor_name": None,
        "doctor_id": str(clinic_setup["doctor"].id),
        "appointment_date": new_start_at.date().isoformat(),
        "appointment_start_at": new_start_at.isoformat(),
        "appointment_end_at": new_end_at.isoformat(),
        "idempotency_key": None,
        "appointment_id": str(appointment_id),
        "tool_result": None,
        "requires_confirmation": False,
        "confirmation_status": "not_required",
        "workflow_action": "start_rescheduling",
        "response": "",
        "error": None,
        "appointment_created": False,
    }

    config = {
        "configurable": {
            "thread_id": f"rescheduling-test-{appointment_id}",
        }
    }

    with patch(
        "app.agent.graph.classify_intent",
        return_value={
            "intent": "reschedule_appointment",
            "error": None,
        },
    ):
        result = await graph.ainvoke(
            initial_state,
            config=config,
            context={"mcp_client": None},
        )

        assert result["confirmation_status"] == "pending"
        assert result["requires_confirmation"] is True
        assert result.get("__interrupt__")

        result = await graph.ainvoke(
            Command(resume=confirmed),
            config=config,
            context={"mcp_client": None},
        )

    db_session.refresh(appointment)

    assert appointment.status == expected_status

    if confirmed:
        assert result["confirmation_status"] == "confirmed"
        assert appointment.start_at == new_start_at.astimezone(timezone.utc)
        assert appointment.end_at == new_end_at.astimezone(timezone.utc)
        assert "rescheduled" in result["response"].lower()
    else:
        assert result["confirmation_status"] == "rejected"
        assert appointment.start_at == old_start_at.astimezone(timezone.utc)
        assert appointment.end_at == old_end_at.astimezone(timezone.utc)


def _next_working_day_ist(days_ahead: int = 2) -> datetime:
    clinic_tz = timezone(timedelta(hours=5, minutes=30))
    candidate = (datetime.now(clinic_tz) + timedelta(days=days_ahead)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )
    # clinic_setup schedules Monday (0) through Saturday (5).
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


def test_validate_requested_slot_available_preserves_booking_request(
    db_session,
    clinic_setup,
):
    start_at = _next_working_day_ist(2)
    end_at = start_at + timedelta(minutes=30)
    booking_request = {
        "doctor_id": str(clinic_setup["doctor"].id),
        "start_at": start_at.isoformat(),
        "end_at": end_at.isoformat(),
    }

    state = {
        "clinic_id": str(clinic_setup["clinic"].id),
        "doctor_id": str(clinic_setup["doctor"].id),
        "doctor_name": clinic_setup["doctor"].full_name,
        "appointment_date": start_at.date().isoformat(),
        "appointment_start_at": start_at.isoformat(),
        "appointment_end_at": end_at.isoformat(),
        "requires_confirmation": True,
        "confirmation_status": "pending",
        "tool_result": {"booking_request": booking_request},
        "response": "Please confirm your appointment.",
        "error": None,
    }

    result = validate_requested_slot(
        state,
        session_factory=_make_savepoint_session_factory(db_session),
    )

    assert result["slot_available"] is True
    assert result["requires_confirmation"] is True
    assert result["confirmation_status"] == "pending"
    assert result["error"] is None
    assert result["tool_result"]["booking_request"] == booking_request
    assert result["doctor_id"] == str(clinic_setup["doctor"].id)
    assert "confirm" in result["response"].lower()


def test_validate_requested_slot_matches_utc_equivalent_interval(
    db_session,
    clinic_setup,
):
    start_ist = _next_working_day_ist(2)
    end_ist = start_ist + timedelta(minutes=30)
    start_utc = start_ist.astimezone(timezone.utc)
    end_utc = end_ist.astimezone(timezone.utc)

    state = {
        "clinic_id": str(clinic_setup["clinic"].id),
        "doctor_id": str(clinic_setup["doctor"].id),
        "doctor_name": clinic_setup["doctor"].full_name,
        "appointment_date": start_utc.date().isoformat(),
        "appointment_start_at": start_utc.isoformat(),
        "appointment_end_at": end_utc.isoformat(),
        "requires_confirmation": True,
        "confirmation_status": "pending",
        "tool_result": {
            "booking_request": {
                "doctor_id": str(clinic_setup["doctor"].id),
                "start_at": start_utc.isoformat(),
                "end_at": end_utc.isoformat(),
            }
        },
        "response": "",
        "error": None,
    }

    result = validate_requested_slot(
        state,
        session_factory=_make_savepoint_session_factory(db_session),
    )

    assert result["slot_available"] is True
    assert result["requires_confirmation"] is True
    assert result["confirmation_status"] == "pending"


def test_validate_requested_slot_unavailable_returns_alternatives(
    db_session,
    clinic_setup,
):
    start_at = _next_working_day_ist(2)
    end_at = start_at + timedelta(minutes=30)

    # Occupy the requested slot.
    db_session.add(
        Appointment(
            clinic_id=clinic_setup["clinic"].id,
            patient_id=clinic_setup["patient"].id,
            doctor_id=clinic_setup["doctor"].id,
            start_at=start_at,
            end_at=end_at,
            status="confirmed",
        )
    )
    db_session.flush()

    state = {
        "clinic_id": str(clinic_setup["clinic"].id),
        "doctor_id": str(clinic_setup["doctor"].id),
        "doctor_name": clinic_setup["doctor"].full_name,
        "appointment_date": start_at.date().isoformat(),
        "appointment_start_at": start_at.isoformat(),
        "appointment_end_at": end_at.isoformat(),
        "requires_confirmation": True,
        "confirmation_status": "pending",
        "tool_result": {
            "booking_request": {
                "doctor_id": str(clinic_setup["doctor"].id),
                "start_at": start_at.isoformat(),
                "end_at": end_at.isoformat(),
            }
        },
        "response": "Please confirm your appointment.",
        "error": None,
    }

    result = validate_requested_slot(
        state,
        session_factory=_make_savepoint_session_factory(db_session),
    )

    assert result["slot_available"] is False
    assert result["requires_confirmation"] is False
    assert result["confirmation_status"] == "not_required"
    assert "not available" in result["response"].lower()
    assert len(result["tool_result"]["available_slots"]) > 0
    assert all(
        slot["start_at"] != start_at.isoformat()
        for slot in result["tool_result"]["available_slots"]
    )


def test_validate_requested_slot_rejects_clinic_holiday(
    db_session,
    clinic_setup,
):
    from app.models.clinic.clinic_holiday import ClinicHoliday

    start_at = _next_working_day_ist(3)
    end_at = start_at + timedelta(minutes=30)

    db_session.add(
        ClinicHoliday(
            clinic_id=clinic_setup["clinic"].id,
            holiday_date=start_at.date(),
            name="Clinic Maintenance Day",
        )
    )
    db_session.flush()

    state = {
        "clinic_id": str(clinic_setup["clinic"].id),
        "doctor_id": str(clinic_setup["doctor"].id),
        "doctor_name": clinic_setup["doctor"].full_name,
        "appointment_date": start_at.date().isoformat(),
        "appointment_start_at": start_at.isoformat(),
        "appointment_end_at": end_at.isoformat(),
        "requires_confirmation": True,
        "confirmation_status": "pending",
        "tool_result": {},
        "response": "",
        "error": None,
    }

    result = validate_requested_slot(
        state,
        session_factory=_make_savepoint_session_factory(db_session),
    )

    assert result["slot_available"] is False
    assert result["requires_confirmation"] is False
    assert result["confirmation_status"] == "not_required"
    assert result["tool_result"]["available_slots"] == []
    assert "no open slots" in result["response"].lower()


def test_validate_requested_slot_rejects_doctor_leave(
    db_session,
    clinic_setup,
):
    from app.models.clinic.doctor_leave import DoctorLeave

    start_at = _next_working_day_ist(4)
    end_at = start_at + timedelta(minutes=30)

    db_session.add(
        DoctorLeave(
            doctor_id=clinic_setup["doctor"].id,
            start_at=start_at - timedelta(minutes=30),
            end_at=end_at + timedelta(minutes=30),
            reason="Personal leave",
        )
    )
    db_session.flush()

    state = {
        "clinic_id": str(clinic_setup["clinic"].id),
        "doctor_id": str(clinic_setup["doctor"].id),
        "doctor_name": clinic_setup["doctor"].full_name,
        "appointment_date": start_at.date().isoformat(),
        "appointment_start_at": start_at.isoformat(),
        "appointment_end_at": end_at.isoformat(),
        "requires_confirmation": True,
        "confirmation_status": "pending",
        "tool_result": {},
        "response": "",
        "error": None,
    }

    result = validate_requested_slot(
        state,
        session_factory=_make_savepoint_session_factory(db_session),
    )

    assert result["slot_available"] is False
    assert result["requires_confirmation"] is False
    assert result["confirmation_status"] == "not_required"
    assert "not available" in result["response"].lower()
    assert len(result["tool_result"]["available_slots"]) > 0


def test_validate_requested_slot_hides_internal_exception(
    db_session,
    clinic_setup,
):
    start_at = _next_working_day_ist(2)
    end_at = start_at + timedelta(minutes=30)

    state = {
        "clinic_id": str(clinic_setup["clinic"].id),
        "doctor_id": str(clinic_setup["doctor"].id),
        "appointment_start_at": start_at.isoformat(),
        "appointment_end_at": end_at.isoformat(),
        "requires_confirmation": True,
        "confirmation_status": "pending",
        "tool_result": {},
        "response": "",
        "error": None,
    }

    with patch(
        "app.agent.nodes.get_available_slots",
        side_effect=RuntimeError("SECRET_DB_PASSWORD_LEAK"),
    ):
        result = validate_requested_slot(
            state,
            session_factory=_make_savepoint_session_factory(db_session),
        )

    assert result["slot_available"] is False
    assert result["requires_confirmation"] is False
    assert "SECRET_DB_PASSWORD_LEAK" not in result["response"]
    assert "SECRET_DB_PASSWORD_LEAK" not in (result["error"] or "")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("confirmed", "expected_count"),
    [
        (True, 1),
        (False, 0),
    ],
)

async def test_booking_workflow_validates_slot_and_requires_confirmation(
    db_session,
    clinic_setup,
    confirmed,
    expected_count,
):
    import uuid as uuid_lib

    session_factory = _make_savepoint_session_factory(db_session)
    start_at = _next_working_day_ist(5)
    end_at = start_at + timedelta(minutes=30)

    initial_state = {
        "messages": [],
        "user_message": "Book an appointment",
        "intent": "book_appointment",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "user_role": "patient",
        "specialisation_name": None,
        "doctor_name": clinic_setup["doctor"].full_name,
        "doctor_id": None,
        "appointment_date": None,
        "appointment_start_at": start_at.isoformat(),
        "appointment_end_at": None,
        "idempotency_key": str(uuid_lib.uuid4()),
        "appointment_id": None,
        "slot_available": None,
        "tool_result": None,
        "requires_confirmation": False,
        "confirmation_status": "not_required",
        "workflow_action": "start_booking",
        "response": "",
        "error": None,
        "appointment_created": False,
    }

    config = {
        "configurable": {
            "thread_id": f"booking-validation-test-{uuid_lib.uuid4()}",
        }
    }

    with (
        patch(
            "app.agent.graph.classify_intent",
            return_value={
                "intent": "book_appointment",
                "doctor_name": clinic_setup["doctor"].full_name,
                "appointment_start_at": start_at.isoformat(),
                "error": None,
            },
        ),
        patch("app.agent.nodes.SessionLocal", session_factory),
    ):
        graph = build_receptionist_graph(
            checkpointer=InMemorySaver(),
            session_factory=session_factory,
        )

        paused = await graph.ainvoke(
            initial_state,
            config=config,
            context={"mcp_client": None},
        )

        # Must validate slot and interrupt before creating any appointment.
        assert paused["slot_available"] is True
        assert paused["requires_confirmation"] is True
        assert paused["confirmation_status"] == "pending"
        assert paused.get("__interrupt__")
        assert (
            db_session.query(Appointment)
            .filter(Appointment.patient_id == clinic_setup["patient"].id)
            .count()
            == 0
        )

        resumed = await graph.ainvoke(
            Command(resume=confirmed),
            config=config,
            context={"mcp_client": None},
        )

    created_count = (
        db_session.query(Appointment)
        .filter(Appointment.patient_id == clinic_setup["patient"].id)
        .count()
    )

    assert created_count == expected_count
    assert resumed["slot_available"] is True

    if confirmed:
        assert resumed["appointment_created"] is True
        assert resumed["confirmation_status"] == "confirmed"
    else:
        assert resumed["appointment_created"] is False
        assert resumed["confirmation_status"] == "rejected"


@pytest.mark.asyncio
async def test_booking_workflow_stops_without_interrupt_when_slot_unavailable(
    db_session,
    clinic_setup,
):
    import uuid as uuid_lib

    session_factory = _make_savepoint_session_factory(db_session)
    start_at = _next_working_day_ist(5)
    end_at = start_at + timedelta(minutes=30)

    # Pre-book the slot so it is unavailable.
    db_session.add(
        Appointment(
            clinic_id=clinic_setup["clinic"].id,
            patient_id=clinic_setup["patient"].id,
            doctor_id=clinic_setup["doctor"].id,
            start_at=start_at,
            end_at=end_at,
            status="confirmed",
        )
    )
    db_session.flush()

    initial_state = {
        "messages": [],
        "user_message": "Book an appointment",
        "intent": "book_appointment",
        "user_id": str(clinic_setup["patient"].id),
        "clinic_id": str(clinic_setup["clinic"].id),
        "user_role": "patient",
        "specialisation_name": None,
        "doctor_name": clinic_setup["doctor"].full_name,
        "doctor_id": None,
        "appointment_date": None,
        "appointment_start_at": start_at.isoformat(),
        "appointment_end_at": None,
        "idempotency_key": str(uuid_lib.uuid4()),
        "appointment_id": None,
        "slot_available": None,
        "tool_result": None,
        "requires_confirmation": False,
        "confirmation_status": "not_required",
        "workflow_action": "start_booking",
        "response": "",
        "error": None,
        "appointment_created": False,
    }

    config = {
        "configurable": {
            "thread_id": f"booking-unavailable-test-{uuid_lib.uuid4()}",
        }
    }

    with (
        patch(
            "app.agent.graph.classify_intent",
            return_value={
                "intent": "book_appointment",
                "doctor_name": clinic_setup["doctor"].full_name,
                "appointment_start_at": start_at.isoformat(),
                "error": None,
            },
        ),
        patch("app.agent.nodes.SessionLocal", session_factory),
    ):
        graph = build_receptionist_graph(
            checkpointer=InMemorySaver(),
            session_factory=session_factory,
        )

        result = await graph.ainvoke(
            initial_state,
            config=config,
            context={"mcp_client": None},
        )

    assert result["slot_available"] is False
    assert result["requires_confirmation"] is False
    assert result["confirmation_status"] == "not_required"
    assert not result.get("__interrupt__")
    assert result["appointment_created"] is False
    assert "not available" in result["response"].lower()
    # Still only the pre-existing appointment.
    assert (
        db_session.query(Appointment)
        .filter(Appointment.patient_id == clinic_setup["patient"].id)
        .count()
        == 1
    )

def test_booking_context_preserved_across_doctor_date_and_time_followups():
    llm_results = [
        SimpleNamespace(
            intent="book_appointment",
            doctor_name="Dr. Arun Kumar",
            specialisation_name=None,
            appointment_id=None,
            appointment_date=None,
            appointment_start_at=None,
            preferred_time_start=None,
            preferred_time_end=None,
        ),
        SimpleNamespace(
            intent="book_appointment",
            doctor_name=None,
            specialisation_name=None,
            appointment_id=None,
            appointment_date="2027-01-02",
            appointment_start_at=None,
            preferred_time_start=None,
            preferred_time_end=None,
        ),
        SimpleNamespace(
            intent="book_appointment",
            doctor_name=None,
            specialisation_name=None,
            appointment_id=None,
            appointment_date=None,
            appointment_start_at=None,
            preferred_time_start="14:00",
            preferred_time_end=None,
        ),
    ]

    with patch("app.agent.nodes.get_llm") as mock_get_llm:
        mock_llm = mock_get_llm.return_value.with_structured_output.return_value
        mock_llm.invoke.side_effect = llm_results

        state = {
            "intent": None,
            "user_message": "I want to book with Dr. Arun Kumar.",
            "doctor_name": None,
            "doctor_id": None,
            "specialisation_name": None,
            "appointment_id": None,
            "appointment_date": None,
            "appointment_start_at": None,
            "appointment_end_at": None,
            "preferred_time_start": None,
            "preferred_time_end": None,
            "workflow_action": None,
            "appointment_created": False,
        }

        for message in [
            "I want to book with Dr. Arun Kumar.",
            "2 January 2027",
            "afternoon at 2.00 pm",
        ]:
            state["user_message"] = message
            result = classify_intent(state)
            state.update(result)

    assert state["intent"] == "book_appointment"
    assert state["doctor_name"] == "Dr. Arun Kumar"
    assert state["appointment_date"] == "2027-01-02"
    assert state["preferred_time_start"] == "14:00"
    assert state["appointment_start_at"] == "2027-01-02T14:00:00+05:30"

def test_afternoon_window_does_not_create_exact_appointment_time():
    llm_result = SimpleNamespace(
        intent="book_appointment",
        doctor_name=None,
        specialisation_name=None,
        appointment_id=None,
        appointment_date=None,
        appointment_start_at=None,
        preferred_time_start="13:00",
        preferred_time_end="17:00",
    )

    state = {
        "intent": "book_appointment",
        "user_message": "afternoon",
        "doctor_name": "Dr. Arun Kumar",
        "doctor_id": None,
        "specialisation_name": "General Dentistry",
        "appointment_id": None,
        "appointment_date": "2027-01-02",
        "appointment_start_at": None,
        "appointment_end_at": None,
        "preferred_time_start": None,
        "preferred_time_end": None,
        "workflow_action": None,
        "appointment_created": False,
    }

    with patch("app.agent.nodes.get_llm") as mock_get_llm:
        mock_llm = (
            mock_get_llm.return_value
            .with_structured_output.return_value
        )
        mock_llm.invoke.return_value = llm_result

        result = classify_intent(state)

    assert result["intent"] == "book_appointment"
    assert result["appointment_date"] == "2027-01-02"
    assert result["preferred_time_start"] == "13:00"
    assert result["preferred_time_end"] == "17:00"
    assert result["appointment_start_at"] is None


def test_booking_context_preserved_when_user_provides_date_only():
    llm_result = SimpleNamespace(
        intent="general",
        doctor_name=None,
        specialisation_name=None,
        appointment_id=None,
        appointment_date="2027-01-02",
        appointment_start_at=None,
        preferred_time_start=None,
        preferred_time_end=None,
    )

    state = {
        "intent": "book_appointment",
        "user_message": "2 January 2027",
        "doctor_name": "Dr. Arun Kumar",
        "doctor_id": None,
        "specialisation_name": "General Dentistry",
        "appointment_id": None,
        "appointment_date": None,
        "appointment_start_at": None,
        "appointment_end_at": None,
        "preferred_time_start": None,
        "preferred_time_end": None,
        "workflow_action": None,
        "appointment_created": False,
    }

    with patch("app.agent.nodes.get_llm") as mock_get_llm:
        mock_llm = (
            mock_get_llm.return_value
            .with_structured_output.return_value
        )
        mock_llm.invoke.return_value = llm_result

        result = classify_intent(state)

    assert result["intent"] == "book_appointment"
    assert result["doctor_name"] == "Dr. Arun Kumar"
    assert result["appointment_date"] == "2027-01-02"
    assert result["appointment_start_at"] is None
