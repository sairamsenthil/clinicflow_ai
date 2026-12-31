
import inspect
import time
from typing import Literal

from langgraph.graph import StateGraph, START, END
from app.agent.state import ReceptionistState, ReceptionistContext
from app.db.session import SessionLocal
from app.services.observability.trace_store import record_stage
from app.agent.nodes import (
    classify_intent,
    execute_booking,
    general_response,
    policy_response,
    doctor_search_response,
    availability_response,
    appointment_history_response,
    security_refusal_response,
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
    "history",
    "booking",
    "rescheduling",
    "cancellation",
    "security_refusal",
    "general",
]:
    intent = state["intent"]

    if intent == "security_refusal":
        return "security_refusal"

    if intent == "policy_question":
        return "policy"

    if intent == "clinic_information":
        return "clinic"

    if intent == "find_doctor":
        return "doctor"

    if intent == "check_availability":
        return "availability"

    if intent == "appointment_history":
        return "history"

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

def _summarize_state(state: dict | None) -> dict:
    if not isinstance(state, dict):
        return {}
    keys = (
        "intent",
        "doctor_name",
        "doctor_id",
        "specialisation_name",
        "appointment_date",
        "appointment_start_at",
        "appointment_end_at",
        "appointment_id",
        "slot_available",
        "workflow_action",
        "requires_confirmation",
        "confirmation_status",
        "appointment_created",
        "error",
    )
    return {k: state[k] for k in keys if k in state and state[k] is not None}


def _instrument_node(name: str, fn):
    fn_accepts_runtime = "runtime" in inspect.signature(fn).parameters
    if inspect.iscoroutinefunction(fn):
        async def _async_wrapper(state, runtime=None, *args, **kwargs):
            started = time.perf_counter()
            try:
                if fn_accepts_runtime:
                    out = await fn(state, runtime=runtime, *args, **kwargs)
                else:
                    out = await fn(state, *args, **kwargs)
                ms = (time.perf_counter() - started) * 1000
                record_stage(
                    stage="node",
                    name=name,
                    status="error" if (isinstance(out, dict) and out.get("error")) else "ok",
                    duration_ms=ms,
                    input_summary=_summarize_state(state),
                    output_summary=_summarize_state(out),
                    error=out.get("error") if isinstance(out, dict) else None,
                )
                return out
            except Exception as exc:
                ms = (time.perf_counter() - started) * 1000
                record_stage(
                    stage="node",
                    name=name,
                    status="error",
                    duration_ms=ms,
                    input_summary=_summarize_state(state),
                    error=type(exc).__name__,
                )
                raise
        return _async_wrapper

    def _sync_wrapper(state, runtime=None, *args, **kwargs):
        started = time.perf_counter()
        try:
            if fn_accepts_runtime:
                out = fn(state, runtime=runtime, *args, **kwargs)
            else:
                out = fn(state, *args, **kwargs)
            ms = (time.perf_counter() - started) * 1000
            record_stage(
                stage="node",
                name=name,
                status="error" if (isinstance(out, dict) and out.get("error")) else "ok",
                duration_ms=ms,
                input_summary=_summarize_state(state),
                output_summary=_summarize_state(out),
                error=out.get("error") if isinstance(out, dict) else None,
            )
            return out
        except Exception as exc:
            ms = (time.perf_counter() - started) * 1000
            record_stage(
                stage="node",
                name=name,
                status="error",
                duration_ms=ms,
                input_summary=_summarize_state(state),
                error=type(exc).__name__,
            )
            raise
    return _sync_wrapper


def build_receptionist_graph(
    checkpointer=None,
    session_factory=SessionLocal,
):

    workflow = StateGraph(
    ReceptionistState,
    context_schema=ReceptionistContext,
)

    workflow.add_node("classify_intent", _instrument_node("classify_intent", classify_intent))
    workflow.add_node("general_response", _instrument_node("general_response", general_response))
    workflow.add_node("policy_response", _instrument_node("policy_response", policy_response))
    workflow.add_node(
        "doctor_search_response",
        _instrument_node(
            "doctor_search_response",
            lambda state: doctor_search_response(
                state,
                session_factory=session_factory,
            ),
        ),
    )
    workflow.add_node(
        "availability_response",
        _instrument_node(
            "availability_response",
            lambda state: availability_response(
                state,
                session_factory=session_factory,
            ),
        ),
    )
    workflow.add_node(
        "appointment_history_response",
        _instrument_node(
            "appointment_history_response",
            lambda state: appointment_history_response(
                state,
                session_factory=session_factory,
            ),
        ),
    )
    workflow.add_node("security_refusal_response", _instrument_node("security_refusal_response", security_refusal_response))
    workflow.add_node(
        "prepare_booking_confirmation",
        _instrument_node(
            "prepare_booking_confirmation",
            lambda state: prepare_booking_confirmation(
                state,
                session_factory=session_factory,
            ),
        ),
    )
    workflow.add_node(
        "validate_requested_slot",
        _instrument_node(
            "validate_requested_slot",
            lambda state: validate_requested_slot(
                state,
                session_factory=session_factory,
            ),
        ),
    )
    workflow.add_node("request_booking_confirmation", _instrument_node("request_booking_confirmation", request_booking_confirmation))
    workflow.add_node("clinic_information_response", _instrument_node("clinic_information_response", clinic_information_response))
    workflow.add_node(
        "execute_booking",
        _instrument_node(
            "execute_booking",
            lambda state: execute_booking(state, session_factory=session_factory),
        ),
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
            "history": "appointment_history_response",
            "booking": "prepare_booking_confirmation",
            "rescheduling": "prepare_rescheduling_confirmation",
            "cancellation": "prepare_cancellation_confirmation",
            "security_refusal": "security_refusal_response",
            "general": "general_response",
            "clinic": "clinic_information_response",
        },
    )

    workflow.add_edge("policy_response", END)
    workflow.add_edge("general_response", END)
    workflow.add_edge("doctor_search_response", END)
    workflow.add_edge("availability_response", END)
    workflow.add_edge("appointment_history_response", END)
    workflow.add_edge("security_refusal_response", END)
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

    workflow.add_edge("execute_booking", END)
    workflow.add_edge("execute_rescheduling", END)

    workflow.add_edge("execute_cancellation", END)

    return workflow.compile(checkpointer=checkpointer)


receptionist_graph = build_receptionist_graph()
