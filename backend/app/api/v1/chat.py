import asyncio
import logging
import time
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.api.v1.dependencies import require_patient
from app.services.observability.trace_store import (
    reset_current_trace,
    set_current_trace,
    trace_store,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])

CONFIRMATION_NODES = {
    "start_booking": "request_booking_confirmation",
    "start_cancellation": "request_cancellation_confirmation",
    "start_rescheduling": "request_rescheduling_confirmation",
}


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID | None = None


class ChatConfirmationRequest(BaseModel):
    conversation_id: UUID
    confirmed: bool


def _build_chat_thread_id(
    clinic_id: UUID | str,
    user_id: UUID | str,
    conversation_id: UUID | str,
) -> str:
    return f"clinicflow:{clinic_id}:{user_id}:{conversation_id}"


def _get_pending_confirmation_node(snapshot: Any) -> str | None:
    """
    Return the awaiting confirmation node only when the checkpoint
    genuinely has an unresolved user-confirmation interrupt.
    Ordinary next nodes/tasks must never be treated as interrupts.
    """
    if not snapshot or not getattr(snapshot, "values", None):
        return None

    values = snapshot.values
    workflow_action = values.get("workflow_action")
    expected_node = CONFIRMATION_NODES.get(workflow_action)
    if expected_node is None:
        return None

    if getattr(snapshot, "next", ()) != (expected_node,):
        return None

    if (
        values.get("confirmation_status") != "pending"
        or not values.get("requires_confirmation")
    ):
        return None

    tasks = getattr(snapshot, "tasks", None) or ()
    has_interrupt = any(bool(getattr(task, "interrupts", None)) for task in tasks)
    if not has_interrupt:
        return None

    return expected_node


class ChatResponse(BaseModel):
    conversation_id: UUID
    response: str
    requires_confirmation: bool = False
    confirmation_status: str = "not_required"
    workflow_action: str | None = None
    appointment_created: bool = False
    interrupted: bool = False


@router.post(
    "/",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
)
async def chat(
    payload: ChatRequest,
    request: Request,
    current_user: Any = Depends(require_patient),
):
    request_started = time.perf_counter()
    request_id = uuid4().hex[:8]

    graph = getattr(request.app.state, "receptionist_graph", None)
    mcp_client = getattr(request.app.state, "mcp_client", None)

    if graph is None or mcp_client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Receptionist service is not available.",
        )

    conversation_id = payload.conversation_id or uuid4()

    # Scope checkpoint threads to the authenticated clinic and patient.
    thread_id = _build_chat_thread_id(
        current_user.clinic_id,
        current_user.id,
        conversation_id,
    )

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    logger.info(
        "CHAT START | req=%s | conv=%s",
        request_id,
        conversation_id,
    )

    trace = trace_store.start_trace(
        clinic_id=str(current_user.clinic_id),
        user_id=str(current_user.id),
        conversation_id=str(conversation_id),
        message=payload.message,
        endpoint="/api/v1/chat/",
        trace_id=request_id,
    )

    try:
        ckpt_started = time.perf_counter()
        snapshot = await graph.aget_state(config)
        ckpt_ms = (time.perf_counter() - ckpt_started) * 1000

        pending_node = _get_pending_confirmation_node(snapshot)
        trace_store.add_step(
            trace,
            name="checkpoint_read",
            status="ok",
            duration_ms=ckpt_ms,
            output_summary={"next": list(getattr(snapshot, "next", ()) or ()), "pending_node": pending_node},
        )

        logger.info(
            "CHAT CHECKPOINT | req=%s | read_ms=%.1f | next=%s | "
            "pending_node=%s | workflow_action=%s | confirmation_status=%s | "
            "requires_confirmation=%s",
            request_id,
            ckpt_ms,
            getattr(snapshot, "next", None) if snapshot else None,
            pending_node,
            snapshot.values.get("workflow_action")
            if snapshot and snapshot.values
            else None,
            snapshot.values.get("confirmation_status")
            if snapshot and snapshot.values
            else None,
            snapshot.values.get("requires_confirmation")
            if snapshot and snapshot.values
            else None,
        )

        if pending_node is not None:
            pending_values = snapshot.values or {}

            reminder = (
                "You have a previous appointment action awaiting confirmation.\n\n"
                "Please confirm or decline the previous appointment before "
                "we process your new request.\n\n"
                "Your previous appointment proposal is still pending. "
                "Once you resolve it, please send your new date or time again."
            )

            trace_store.add_step(
                trace,
                name="pending_confirmation_reminder",
                status="ok",
                output_summary={
                    "pending_node": pending_node,
                    "action": pending_values.get("workflow_action"),
                },
            )

            trace_store.finish_trace(
                trace,
                status="ok",
                total_duration_ms=(
                    time.perf_counter() - request_started
                ) * 1000,
                result={
                    "response": reminder,
                    "pending_confirmation": True,
                },
            )

            return ChatResponse(
                conversation_id=conversation_id,
                response=reminder,
                requires_confirmation=True,
                confirmation_status=(
                    pending_values.get("confirmation_status")
                    or "pending"
                ),
                workflow_action=pending_values.get("workflow_action"),
                appointment_created=False,
                interrupted=True,
            )

        # Reset transient terminal flags on every new ordinary turn while
        # preserving conversation messages and valid clarification fields.
        initial_state = {
            "messages": [HumanMessage(content=payload.message)],
            "user_message": payload.message,
            "user_id": str(current_user.id),
            "clinic_id": str(current_user.clinic_id),
            "user_role": current_user.role,
            "idempotency_key": None,
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "appointment_created": False,
            "slot_available": None,
            "error": None,
        }

        graph_started = time.perf_counter()
        trace_token = set_current_trace(trace)
        try:
            result = await graph.ainvoke(
                initial_state,
                config=config,
                context={"mcp_client": mcp_client},
            )
        finally:
            reset_current_trace(trace_token)
        graph_ms = (time.perf_counter() - graph_started) * 1000
        total_ms = (time.perf_counter() - request_started) * 1000

        interrupted = bool(result.get("__interrupt__"))
        trace_store.add_step(
            trace,
            name="graph_invoke",
            status="ok",
            duration_ms=graph_ms,
            input_summary={"message": payload.message[:200]},
            output_summary={
                "intent": result.get("intent"),
                "workflow_action": result.get("workflow_action"),
                "interrupted": interrupted,
                "appointment_created": bool(result.get("appointment_created", False)),
            },
        )
        trace_store.finish_trace(
            trace,
            status="ok",
            total_duration_ms=total_ms,
            result=result,
        )
        logger.info(
            "CHAT DONE | req=%s | conv=%s | intent=%s | graph_ms=%.1f | "
            "total_ms=%.1f | interrupted=%s | appointment_created=%s",
            request_id,
            conversation_id,
            result.get("intent"),
            graph_ms,
            total_ms,
            interrupted,
            bool(result.get("appointment_created", False)),
        )

        return ChatResponse(
            conversation_id=conversation_id,
            response=result.get("response") or "I couldn't generate a response.",
            requires_confirmation=bool(result.get("requires_confirmation", False)),
            confirmation_status=result.get(
                "confirmation_status", "not_required"
            ),
            workflow_action=result.get("workflow_action"),
            appointment_created=bool(result.get("appointment_created", False)),
            interrupted=interrupted,
        )

    except HTTPException as exc:
        trace_store.finish_trace(
            trace,
            status="error",
            total_duration_ms=(time.perf_counter() - request_started) * 1000,
            error=str(exc.detail),
        )
        raise
    except Exception:
        trace_store.finish_trace(
            trace,
            status="error",
            total_duration_ms=(time.perf_counter() - request_started) * 1000,
            error="Internal error processing chat message.",
        )
        logger.exception("Chat request failed | req=%s", request_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process your message. Please try again.",
        )


@router.post(
    "/confirmation",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
)
async def confirm_chat_booking(
    payload: ChatConfirmationRequest,
    request: Request,
    current_user: Any = Depends(require_patient),
):
    request_started = time.perf_counter()
    request_id = uuid4().hex[:8]

    graph = getattr(request.app.state, "receptionist_graph", None)
    mcp_client = getattr(request.app.state, "mcp_client", None)

    if graph is None or mcp_client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Receptionist service is not available.",
        )

    thread_id = _build_chat_thread_id(
        current_user.clinic_id,
        current_user.id,
        payload.conversation_id,
    )

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    try:
        ckpt_started = time.perf_counter()
        snapshot = await graph.aget_state(config)
        ckpt_ms = (time.perf_counter() - ckpt_started) * 1000

        logger.info(
            "CHAT CONFIRM CHECKPOINT | req=%s | read_ms=%.1f | next=%s | "
            "workflow_action=%s | confirmation_status=%s | requires_confirmation=%s",
            request_id,
            ckpt_ms,
            getattr(snapshot, "next", None) if snapshot else None,
            snapshot.values.get("workflow_action")
            if snapshot and snapshot.values
            else None,
            snapshot.values.get("confirmation_status")
            if snapshot and snapshot.values
            else None,
            snapshot.values.get("requires_confirmation")
            if snapshot and snapshot.values
            else None,
        )

        if not snapshot or not snapshot.values:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No pending confirmation found for this conversation.",
            )

        saved_state = snapshot.values

        # Enforce user and clinic ownership against checkpoint state.
        if (
            str(saved_state.get("user_id")) != str(current_user.id)
            or str(saved_state.get("clinic_id")) != str(current_user.clinic_id)
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No pending confirmation found for this conversation.",
            )

        pending_node = _get_pending_confirmation_node(snapshot)
        if pending_node is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Conversation is not awaiting confirmation.",
            )

        workflow_action = saved_state.get("workflow_action")
        if (
            workflow_action == "start_booking"
            and payload.confirmed
            and not saved_state.get("idempotency_key")
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Booking workflow is missing an idempotency key. "
                    "Please start a new booking request."
                ),
            )

        graph_started = time.perf_counter()
        result = await graph.ainvoke(
            Command(resume=payload.confirmed),
            config=config,
            context={"mcp_client": mcp_client},
        )
        graph_ms = (time.perf_counter() - graph_started) * 1000
        total_ms = (time.perf_counter() - request_started) * 1000

        logger.info(
            "CHAT CONFIRM DONE | req=%s | conv=%s | action=%s | confirmed=%s | "
            "graph_ms=%.1f | total_ms=%.1f | appointment_created=%s",
            request_id,
            payload.conversation_id,
            workflow_action,
            payload.confirmed,
            graph_ms,
            total_ms,
            bool(result.get("appointment_created", False)),
        )

        return ChatResponse(
            conversation_id=payload.conversation_id,
            response=result.get("response") or "Confirmation processed.",
            requires_confirmation=bool(result.get("requires_confirmation", False)),
            confirmation_status=result.get(
                "confirmation_status", "not_required"
            ),
            workflow_action=result.get("workflow_action"),
            appointment_created=bool(result.get("appointment_created", False)),
            interrupted=bool(result.get("__interrupt__")),
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Chat confirmation failed | req=%s", request_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process your confirmation. Please try again.",
        )
