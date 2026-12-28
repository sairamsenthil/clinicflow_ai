import logging
from typing import Any
from uuid import UUID, uuid4
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.api.v1.dependencies import require_patient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])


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

    try:
        # Check whether this conversation has a pending interrupt.
        snapshot = await asyncio.to_thread(
            graph.get_state,
            config,
        )
        logger.info(
    "CHAT CHECKPOINT DEBUG | next=%s | workflow_action=%s | "
    "confirmation_status=%s | requires_confirmation=%s | "
    "tasks=%s",
    snapshot.next if snapshot else None,
    snapshot.values.get("workflow_action") if snapshot else None,
    snapshot.values.get("confirmation_status") if snapshot else None,
    snapshot.values.get("requires_confirmation") if snapshot else None,
    [
        {
            "name": task.name,
            "interrupts": str(task.interrupts),
        }
        for task in snapshot.tasks
    ] if snapshot else None,
)

        if snapshot and snapshot.next:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "A previous action is awaiting confirmation. "
                    "Please confirm or decline it before sending another message."
                ),
            )

        initial_state = {
            "messages": [HumanMessage(content=payload.message)],
            "user_message": payload.message,
            "user_id": str(current_user.id),
            "clinic_id": str(current_user.clinic_id),
            "user_role": current_user.role,
            "workflow_action": None,
            "idempotency_key": None,
            "requires_confirmation": False,
        }

        result = await graph.ainvoke(
        initial_state,
        config=config,
        context={"mcp_client": mcp_client},
    )

        return ChatResponse(
            conversation_id=conversation_id,
            response=result.get("response") or "I couldn't generate a response.",
            requires_confirmation=result.get("requires_confirmation", False),
            confirmation_status=result.get(
                "confirmation_status", "not_required"
            ),
            workflow_action=result.get("workflow_action"),
            appointment_created=result.get("appointment_created", False),
            interrupted=bool(result.get("__interrupt__")),
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Chat request failed")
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
        snapshot = await graph.aget_state(config)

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

        workflow_action = saved_state.get("workflow_action")
        expected_confirmation_node = {
            "start_booking": "request_booking_confirmation",
        }.get(workflow_action)

        if (
            expected_confirmation_node is None
            or snapshot.next != (expected_confirmation_node,)
            or saved_state.get("confirmation_status") != "pending"
            or not saved_state.get("requires_confirmation")
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Conversation is not awaiting booking confirmation.",
            )

        if payload.confirmed and not saved_state.get("idempotency_key"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Booking workflow is missing an idempotency key. Please start a new booking request.",
            )

        result = await graph.ainvoke(
            Command(resume=payload.confirmed),
            config=config,
            context={"mcp_client": mcp_client},
        )

        return ChatResponse(
            conversation_id=payload.conversation_id,
            response=result.get("response") or "Confirmation processed.",
            requires_confirmation=result.get("requires_confirmation", False),
            confirmation_status=result.get(
                "confirmation_status", "not_required"
            ),
            workflow_action=result.get("workflow_action"),
            appointment_created=result.get("appointment_created", False),
            interrupted=bool(result.get("__interrupt__")),
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Chat confirmation failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process your confirmation. Please try again.",
        )