
from typing import Literal

from langgraph.graph import StateGraph, START, END
from app.agent.state import ReceptionistState, ReceptionistContext
from app.db.session import SessionLocal
from app.agent.nodes import (
    classify_intent,
    execute_booking,
    general_response,
    policy_response,
    doctor_search_response,
    availability_response,
    prepare_booking_confirmation,
    validate_requested_slot,
    request_booking_confirmation,
    clinic_information_response,
    prepare_cancellation_confirmation,
    request_cancellation_confirmation,
    execute_cancellation,
    prepare_rescheduling_confirmation,
    request_rescheduling_confirmation,
    execute_rescheduling,
)

def route_by_intent(
    state: ReceptionistState,
) -> Literal[
    "policy",
    "clinic",
    "doctor",
    "availability",
    "booking",
    "rescheduling",
    "cancellation",
    "general",
]:
    intent = state["intent"]

    if intent == "policy_question":
        return "policy"

    if intent == "clinic_information":
        return "clinic"

    if intent == "find_doctor":
        return "doctor"

    if intent == "check_availability":
        return "availability"

    if intent == "book_appointment":
        return "booking"

    if intent == "reschedule_appointment":
        return "rescheduling"

    if intent == "cancel_appointment":
        return "cancellation"

    return "general"


def route_after_booking_preparation(state: ReceptionistState):
    if state.get("requires_confirmation"):
        return "request_confirmation"
    return "end"


def route_after_slot_validation(state: ReceptionistState):
    if (
        state.get("slot_available") is True
        and state.get("requires_confirmation") is True
    ):
        return "request_confirmation"
    return "end"


def route_after_booking_confirmation(state: ReceptionistState):
    if state.get("confirmation_status") == "confirmed":
        return "execute_booking"
    return "end"

def route_after_cancellation_preparation(state: ReceptionistState):
    if state.get("requires_confirmation"):
        return "request_confirmation"
    return "end"


def route_after_cancellation_confirmation(state: ReceptionistState):
    if state.get("confirmation_status") == "confirmed":
        return "execute_cancellation"
    return "end"

def route_after_rescheduling_confirmation(state: ReceptionistState):
    if state.get("confirmation_status") == "confirmed":
        return "execute_rescheduling"
    return "end"

def build_receptionist_graph(
    checkpointer=None,
    session_factory=SessionLocal,
):

    workflow = StateGraph(
    ReceptionistState,
    context_schema=ReceptionistContext,
)

    workflow.add_node("classify_intent", classify_intent)
    workflow.add_node("general_response", general_response)
    workflow.add_node("policy_response", policy_response)
    workflow.add_node("doctor_search_response", doctor_search_response)
    workflow.add_node("availability_response", availability_response)
    workflow.add_node("prepare_booking_confirmation",prepare_booking_confirmation)
    workflow.add_node(
        "validate_requested_slot",
        lambda state: validate_requested_slot(
            state,
            session_factory=session_factory,
            
        ),
    )
    workflow.add_node("request_booking_confirmation",request_booking_confirmation)
    workflow.add_node("clinic_information_response",clinic_information_response)
    workflow.add_node("execute_booking", lambda state: execute_booking(state,session_factory=session_factory),
)
    workflow.add_node(
    "prepare_cancellation_confirmation",
    lambda state: prepare_cancellation_confirmation(
        state,
        session_factory=session_factory,
    ),
)

    workflow.add_node(
        "request_cancellation_confirmation",
        request_cancellation_confirmation,
    )

    workflow.add_node(
        "execute_cancellation",
        lambda state: execute_cancellation(
            state,
            session_factory=session_factory,
        ),
    )
    workflow.add_node(
    "prepare_rescheduling_confirmation",
    lambda state: prepare_rescheduling_confirmation(
        state,
        session_factory=session_factory,
    ),
)
    workflow.add_node(
        "request_rescheduling_confirmation",
        request_rescheduling_confirmation,
    )

    workflow.add_node(
        "execute_rescheduling",
        lambda state: execute_rescheduling(
            state,
            session_factory=session_factory,
        ),
    )
    workflow.add_edge(START, "classify_intent")
    workflow.add_conditional_edges(
        "classify_intent",
        route_by_intent,
        {
            "policy": "policy_response",
            "doctor": "doctor_search_response",
            "availability": "availability_response",
            "booking": "prepare_booking_confirmation",
            "rescheduling": "prepare_rescheduling_confirmation",
            "cancellation": "prepare_cancellation_confirmation",
            "general": "general_response",
            "clinic": "clinic_information_response",
        },
    )

    workflow.add_edge("policy_response", END)
    workflow.add_edge("general_response", END)
    workflow.add_edge("doctor_search_response", END)
    workflow.add_edge("availability_response", END)
    workflow.add_edge("clinic_information_response", END)

    workflow.add_edge(
        "prepare_booking_confirmation",
        "validate_requested_slot",
    )

    workflow.add_conditional_edges(
        "validate_requested_slot",
        route_after_slot_validation,
        {
            "request_confirmation": "request_booking_confirmation",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "request_booking_confirmation",
        route_after_booking_confirmation,
        {
            "execute_booking": "execute_booking",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
    "prepare_cancellation_confirmation",
    route_after_cancellation_preparation,
    {
        "request_confirmation": "request_cancellation_confirmation",
        "end": END,
    },
)

    workflow.add_conditional_edges(
    "request_cancellation_confirmation",
    route_after_cancellation_confirmation,
    {
        "execute_cancellation": "execute_cancellation",
        "end": END,
    },
)

    workflow.add_conditional_edges(
    "request_rescheduling_confirmation",
    route_after_rescheduling_confirmation,
    {
        "execute_rescheduling": "execute_rescheduling",
        "end": END,
    },
)
 

    # workflow.add_conditional_edges(
    #     "request_rescheduling_confirmation",
    #     route_after_cancellation_confirmation,
    #     {
    #         "execute_cancellation": "execute_rescheduling",
    #         "end": END,
    #     },
    # )

    workflow.add_conditional_edges(
    "prepare_rescheduling_confirmation",
    route_after_cancellation_preparation,
    {
        "request_confirmation": "request_rescheduling_confirmation",
        "end": END,
    },
)

    workflow.add_edge("execute_rescheduling", END)

    workflow.add_edge("execute_cancellation", END)

    return workflow.compile(checkpointer=checkpointer)


receptionist_graph = build_receptionist_graph()
