import logging
from typing import Any
from uuid import UUID, uuid4
import asyncio
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage

from app.api.v1.dependencies import require_patient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID | None = None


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
    thread_id = (
        f"clinicflow:{current_user.clinic_id}:"
        f"{current_user.id}:{conversation_id}"
    )

    initial_state = {
        "messages": [HumanMessage(content=payload.message)],
        "user_message": payload.message,
        "user_id": str(current_user.id),
        "clinic_id": str(current_user.clinic_id),
        "user_role": current_user.role,
    }

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    try:
        result = await asyncio.to_thread(
        graph.invoke,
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