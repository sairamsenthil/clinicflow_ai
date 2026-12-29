
from typing import Annotated, Any, Literal
from typing_extensions import TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class ReceptionistState(TypedDict):
    # Conversation history
    messages: Annotated[list[AnyMessage], add_messages]

    # Current patient request
    user_message: str

    # Intent classification
    intent: Literal[
        "policy_question",
        "clinic_information",
        "find_doctor",
        "check_availability",
        "appointment_history",
        "book_appointment",
        "reschedule_appointment",
        "cancel_appointment",
        "security_refusal",
        "general_query",
        "unknown",
    ]

    # Trusted identity context
    user_id: str
    clinic_id: str
    user_role: str

    # Doctor information
    specialisation_name: str | None
    doctor_name: str | None
    doctor_id: str | None

    # Appointment date and preferred time window
    appointment_date: str | None
    preferred_time_start: str | None
    preferred_time_end: str | None

    # Exact appointment slot
    appointment_start_at: str | None
    appointment_end_at: str | None

    # Idempotency
    idempotency_key: str | None

    # Workflow information
    appointment_id: str | None
    slot_available: bool | None
    tool_result: dict[str, Any] | None
    requires_confirmation: bool

    confirmation_status: Literal[
        "not_required",
        "pending",
        "confirmed",
        "rejected",
    ]

    workflow_action: str | None

    # Final response
    response: str
    error: str | None
    appointment_created: bool


class ReceptionistContext(TypedDict):
    mcp_client: Any
