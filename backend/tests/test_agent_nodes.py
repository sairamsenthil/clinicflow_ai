
import pytest
from fastmcp import Client
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
from app.agent.nodes import (
    # Keep your existing imports
    prepare_cancellation_confirmation,
    prepare_rescheduling_confirmation,
)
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