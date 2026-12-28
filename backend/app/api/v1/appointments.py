from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.orm import Session
from datetime import date
from app.services.appointments.availability_service import get_available_slots
from app.schemas.appointment import AvailabilitySlotResponse
from fastapi import Request, HTTPException
from pydantic import BaseModel
from langgraph.types import Command

from app.services.appointments.appointment_service import (
    create_appointment,
    get_my_appointments,
    cancel_appointment,
    reschedule_appointment,
)
from uuid import UUID, uuid4
from app.api.v1.dependencies import (
    get_db,
    get_current_user,
)
from app.models.users.user import User
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentResponse,
) 

router = APIRouter(
    prefix="/appointments",
    tags=["Appointments"],
)

class BookingConfirmationRequest(BaseModel):
    confirmed: bool
    doctor_name: str
    doctor_qualification: str | None = None
    specialisation_name: str
    clinic_name: str
    clinic_address: str | None = None
    clinic_phone: str | None = None
    clinic_email: str | None = None


@router.post(
    "/",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def book_appointment(
    payload: AppointmentCreate,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_appointment(
        db=db,
        current_user=current_user,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.get(
    "/",
    response_model=list[AppointmentResponse],
    status_code=status.HTTP_200_OK,
)

def get_my_appointments_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_my_appointments(
        db=db,
        current_user=current_user,
    )


@router.patch(
    "/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    status_code=status.HTTP_200_OK,
)
def cancel_my_appointment(
    appointment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return cancel_appointment(
        db=db,
        current_user=current_user,
        appointment_id=appointment_id,
    )


@router.patch(
    "/{appointment_id}/reschedule",
    response_model=AppointmentResponse,
    status_code=status.HTTP_200_OK,
)
def reschedule_my_appointment(
    appointment_id: UUID,
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return reschedule_appointment(
        db=db,
        current_user=current_user,
        appointment_id=appointment_id,
        payload=payload,
    )

@router.get(
    "/availability",
    response_model=list[AvailabilitySlotResponse],
    status_code=200,
)

def check_doctor_availability(
    doctor_id: UUID,
    appointment_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_available_slots(
        db=db,
        doctor_id=doctor_id,
        clinic_id=current_user.clinic_id,
        appointment_date=appointment_date,
    )


@router.post(
    "/workflows/{thread_id}/confirmation",
    status_code=status.HTTP_200_OK,
)
async def confirm_booking_workflow(
    thread_id: UUID,
    payload: BookingConfirmationRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    # Only patients can confirm their workflows.
    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient access required.",
        )

    graph = getattr(
        request.app.state,
        "receptionist_graph",
        None,
    )

    if graph is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Receptionist workflow is unavailable.",
        )

    mcp_client = getattr(
        request.app.state,
        "mcp_client",
        None,
    )

    if mcp_client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MCP client is unavailable.",
        )

    config = {
        "configurable": {
            "thread_id": str(thread_id),
        }
    }

    # Retrieve the saved workflow state.
    snapshot = await graph.aget_state(config)

    if not snapshot.values:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking workflow not found.",
        )

    saved_state = snapshot.values

    # Verify ownership and clinic isolation.
    if (
        str(saved_state.get("user_id")) != str(current_user.id)
        or str(saved_state.get("clinic_id")) != str(current_user.clinic_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking workflow not found.",
        )

    # Verify that the workflow is awaiting confirmation.
    workflow_action = saved_state.get("workflow_action")

    expected_confirmation_node = {
    "start_booking": "request_booking_confirmation",
    "start_cancellation": "request_cancellation_confirmation",
    "start_rescheduling": "request_rescheduling_confirmation",
}.get(workflow_action)

    if (
        expected_confirmation_node is None
        or snapshot.next != (expected_confirmation_node,)
        or saved_state.get("confirmation_status") != "pending"
        or not saved_state.get("requires_confirmation")
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Workflow is not awaiting confirmation.",
        )

    # Resume with the authenticated patient's decision.
    result = await graph.ainvoke(
        Command(resume=payload.confirmed),
        config=config,
        context={"mcp_client": mcp_client},
    )

    return {
        "thread_id": str(thread_id),
        "confirmation_status": result.get("confirmation_status"),
        "response": result.get("response"),
        "appointment_created": result.get(
            "appointment_created",
            False,
        ),
        "appointment_id": result.get("appointment_id"),
        "error": result.get("error"),
    }

@router.post(
    "/workflows/cancellation",
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_cancellation_workflow(
    appointment_id: UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient access required.",
        )

    if current_user.clinic_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient is not associated with a clinic.",
        )

    graph = getattr(
        request.app.state,
        "receptionist_graph",
        None,
    )

    if graph is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Receptionist workflow is unavailable.",
        )

    mcp_client = getattr(
        request.app.state,
        "mcp_client",
        None,
    )

    if mcp_client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MCP client is unavailable.",
        )

    thread_id = str(uuid4())

    state = {
        "messages": [],
        "user_message": "I want to cancel my appointment.",
        "workflow_action": "start_cancellation",
        "intent": "unknown",

        "user_id": str(current_user.id),
        "clinic_id": str(current_user.clinic_id),
        "user_role": current_user.role,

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

        "response": "",
        "error": None,
        "appointment_created": False,
    }

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    result = await graph.ainvoke(
        state,
        config=config,
        context={"mcp_client": mcp_client},
    )

    if not result.get("__interrupt__"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Cancellation confirmation workflow could not be started.",
        )

    return {
        "thread_id": thread_id,
        "confirmation_status": result.get("confirmation_status"),
        "requires_confirmation": result.get("requires_confirmation"),
        "response": result.get("response"),
    }


@router.post(
    "/workflows/rescheduling/{appointment_id}",
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_rescheduling_workflow(
    appointment_id: UUID,
    payload: AppointmentCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient access required.",
        )

    if current_user.clinic_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient is not associated with a clinic.",
        )

    graph = getattr(
        request.app.state,
        "receptionist_graph",
        None,
    )

    if graph is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Receptionist workflow is unavailable.",
        )

    mcp_client = getattr(
        request.app.state,
        "mcp_client",
        None,
    )

    if mcp_client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MCP client is unavailable.",
        )

    thread_id = str(uuid4())

    state = {
        "messages": [],
        "user_message": "I want to reschedule my appointment.",
        "workflow_action": "start_rescheduling",
        "intent": "unknown",

        # Trusted authenticated identity.
        "user_id": str(current_user.id),
        "clinic_id": str(current_user.clinic_id),
        "user_role": current_user.role,

        # Requested new appointment details.
        "specialisation_name": None,
        "doctor_name": None,
        "doctor_id": str(payload.doctor_id),
        "appointment_date": payload.start_at.date().isoformat(),
        "appointment_start_at": payload.start_at.isoformat(),
        "appointment_end_at": payload.end_at.isoformat(),

        "idempotency_key": None,

        # Existing appointment to reschedule.
        "appointment_id": str(appointment_id),

        "tool_result": None,
        "requires_confirmation": False,
        "confirmation_status": "not_required",
        "response": "",
        "error": None,
        "appointment_created": False,
    }

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    result = await graph.ainvoke(
        state,
        config=config,
        context={"mcp_client": mcp_client},
    )

    if not result.get("__interrupt__"):
        error = result.get("error")

        if error == "Appointment not found.":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error,
            )

        if error == "Appointment is not active.":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=error,
            )

        if error:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error,
            )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Rescheduling confirmation workflow could not be started.",
        )

    return {
        "thread_id": thread_id,
        "confirmation_status": result.get("confirmation_status"),
        "requires_confirmation": result.get("requires_confirmation"),
        "response": result.get("response"),
    }

@router.post(
    "/workflows/booking",
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_booking_workflow(
    payload: AppointmentCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient access required.",
        )

    if current_user.clinic_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient is not associated with a clinic.",
        )

    graph = getattr(
        request.app.state,
        "receptionist_graph",
        None,
    )

    if graph is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Receptionist workflow is unavailable.",
        )

    # Get the application-managed MCP client.
    mcp_client = getattr(
        request.app.state,
        "mcp_client",
        None,
    )

    if mcp_client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MCP client is unavailable.",
        )

    thread_id = str(uuid4())

    state = {
        "messages": [],
        "user_message": "I want to book an appointment.",
        "workflow_action": "start_booking",
        "intent": "unknown",

        # Trusted identity from authenticated backend context.
        "user_id": str(current_user.id),
        "clinic_id": str(current_user.clinic_id),
        "user_role": current_user.role,

        # Booking details from validated request.
        "specialisation_name": None,
        "doctor_name": None,
        "doctor_id": str(payload.doctor_id),
        "appointment_date": payload.start_at.date().isoformat(),
        "appointment_start_at": payload.start_at.isoformat(),
        "appointment_end_at": payload.end_at.isoformat(),

        # Preserve this key for eventual booking execution.
        "idempotency_key": str(uuid4()),

        "appointment_id": None,
        "tool_result": None,
        "requires_confirmation": False,
        "confirmation_status": "not_required",
        "response": "",
        "error": None,
    }

    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    result = await graph.ainvoke(
        state,
        config=config,
        context={"mcp_client": mcp_client},
    )

    if not result.get("__interrupt__"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Booking confirmation workflow could not be started.",
        )

    return {
        "thread_id": thread_id,
        "confirmation_status": result.get("confirmation_status"),
        "requires_confirmation": result.get("requires_confirmation"),
        "response": result.get("response"),
    }
