 
from uuid import UUID
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.types import interrupt
from langgraph.runtime import Runtime

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.users.user import User

from app.agent.state import (
    ReceptionistState,
    ReceptionistContext,
)
from app.agent.prompts import RECEPTIONIST_SYSTEM_PROMPT
from app.agent.mcp_tools import (
    get_clinic_information_tool,
    get_clinic_specialisations_tool,
    get_clinic_holidays_tool,
)

from app.schemas.appointment import AppointmentCreate

from app.services.doctors.doctor_service import search_doctors
from app.services.appointments.appointment_service import (
    create_appointment,
    cancel_appointment,
    reschedule_appointment,
)

from app.services.appointments.appointment_validation import (
    ACTIVE_APPOINTMENT_STATUSES,
    validate_appointment_slot,
)

from app.services.appointments.appointment_validation import (
    validate_appointment_slot,
)
from app.services.appointments.availability_service import (
    get_available_slots,
)

from app.services.rag.answer_generator import generate_policy_answer

Intent = Literal[
    "policy_question",
    "clinic_information",
    "find_doctor",
    "check_availability",
    "book_appointment",
    "reschedule_appointment",
    "cancel_appointment",
    "general_query",
    "unknown",
]


class IntentClassification(BaseModel):
    intent: Intent = Field(
        description="The patient's primary request category."
    )

    specialisation_name: str | None = Field(
        default=None,
        description=(
            "The medical or dental specialisation explicitly "
            "requested by the patient. Return the specialisation "
            "name, or null if none is mentioned."
        ),
    )

    doctor_name: str | None = Field(
        default=None,
        description=(
            "The doctor's name explicitly requested by the patient. "
            "Return the full name, or null if none is mentioned."
        ),
    )

    appointment_start_at: str | None = Field(
    default=None,
    description=(
        "Requested appointment start datetime in ISO 8601 format "
        "with Asia/Kolkata timezone offset (+05:30). "
        "Return null if no date or time is provided."
    ),
    )

def get_llm():
    return ChatOllama(
        model=settings.OLLAMA_CHAT_MODEL,
        base_url=settings.OLLAMA_BASE_URL,
        temperature=0,
    )

def classify_intent(state: ReceptionistState) -> dict:
    """
    Identify patient intent and extract doctor search details.
    """

    workflow_action = state.get("workflow_action")

    if workflow_action == "start_booking":
        return {
            "intent": "book_appointment",
            "error": None,
        }

    if workflow_action == "start_cancellation":
        return {
            "intent": "cancel_appointment",
            "error": None,
        }

    llm = get_llm().with_structured_output(IntentClassification)

    classification_prompt = f"""
    Classify the patient's message into exactly one intent.

    Available intents:
    - policy_question: clinic timings, fees, insurance, refunds, policies
    - clinic_information: clinic address, phone number, email,
      available specialisations, or clinic holidays
    - find_doctor: finding a doctor or specialisation
    - check_availability: checking available appointment dates or slots
    - book_appointment: requesting a new appointment
    - reschedule_appointment: changing an existing appointment
    - cancel_appointment: cancelling an existing appointment
    - general_query: greetings or general conversation
    - unknown: unclear or unsupported request
    - Extract appointment_start_at when the patient requests a booking.
    - Use ISO 8601 format with the Asia/Kolkata timezone offset (+05:30).
    - Use the current date as the reference for relative dates.
    - Return null if the patient has not provided a date and time.
    - Never invent an appointment date or time.

    Also extract:
    - specialisation_name: The exact specialisation mentioned.
    - doctor_name: The doctor's name mentioned.

    Important:
    - Extract specialisation even when the intent is book_appointment.
    - Extract doctor name if explicitly mentioned.
    - Do not invent a specialisation or doctor name.
    - Return null when either value is not mentioned.

    Patient message:
    {state["user_message"]}
    """

    try:
        result = llm.invoke(classification_prompt)

        return {
            "intent": result.intent,
            "specialisation_name": result.specialisation_name,
            "doctor_name": result.doctor_name,
            "appointment_start_at": result.appointment_start_at,
            "error": None,
        }

    except Exception:
        return {
            "intent": "unknown",
            "specialisation_name": None,
            "doctor_name": None,
            "error": "Intent classification failed.",
        }

def general_response(state: ReceptionistState) -> dict:
    """
    Generate a response for greetings and general conversations.
    """

    try:
        llm = get_llm()

        result = llm.invoke([
            SystemMessage(content=RECEPTIONIST_SYSTEM_PROMPT),
            HumanMessage(content=state["user_message"]),
        ])

        return {
            "response": result.content,
            "error": None,
        }

    except Exception:
        return {
            "response": (
                "I'm sorry, I'm unable to process your request right now. "
                "Please try again."
            ),
            "error": "General response generation failed.",
        }

def policy_response(state: ReceptionistState) -> dict:
    """
    Generate a grounded answer using the existing clinic RAG pipeline.
    """

    try:
        result = generate_policy_answer(
            question=state["user_message"],
            k=3,
        )

        return {
            "response": result["answer"],
            "tool_result": {
                "sources": result.get("sources", []),
                "generation_status": result.get(
                    "generation_status",
                    "success",
                ),
                "citation_validation": result.get(
                    "citation_validation"
                ),
            },
            "error": None,
        }

    except Exception:
        return {
            "response": (
                "I'm sorry, I couldn't retrieve the clinic policy "
                "information right now. Please try again shortly."
            ),
            "tool_result": None,
            "error": "Policy retrieval failed.",
        }


def doctor_search_response(state: ReceptionistState) -> dict:
    """
    Search active doctors using the authenticated clinic context.
    """

    clinic_id = state.get("clinic_id")

    if not clinic_id:
        return {
            "response": (
                "I couldn't identify the clinic for your request. "
                "Please try again."
            ),
            "tool_result": None,
            "error": "Missing clinic context.",
        }

    db = SessionLocal()

    try:
        result = search_doctors(
            db=db,
            clinic_id=UUID(str(clinic_id)),
            specialisation_name=state.get("specialisation_name"),
            doctor_name=state.get("doctor_name"),
        )

        if not result:
            return {
                "response": (
                    "I couldn't find any active doctors matching "
                    "your search. Would you like to try another "
                    "specialisation?"
                ),
                "tool_result": {
                    "doctors": [],
                },
                "error": None,
            }

        doctor_details = "\n".join(
            (
                f"- {doctor['doctor_name']} "
                f"({doctor['specialisation']}), "
                f"{doctor['qualification'] or 'Qualification not listed'}, "
                f"{doctor['appointment_duration_minutes']} minutes"
            )
            for doctor in result
        )

        return {
            "response": (
                f"I found the following doctors:\n{doctor_details}"
            ),
            "tool_result": {
                "doctors": result,
            },
            "error": None,
        }

    except Exception:
        return {
            "response": (
                "I'm sorry, I couldn't retrieve doctor information "
                "right now. Please try again."
            ),
            "tool_result": None,
            "error": "Doctor search failed.",
        }

    finally:
        db.close()

def availability_response(state: ReceptionistState) -> dict:
    """
    Retrieve available appointment slots for a doctor.
    """

    clinic_id = state.get("clinic_id")
    doctor_id = state.get("doctor_id")
    appointment_date = state.get("appointment_date")

    if not clinic_id or not doctor_id or not appointment_date:
        return {
            "response": (
                "Please provide the doctor and the date "
                "for which you want to check availability."
            ),
            "tool_result": None,
            "error": None,
        }

    db = SessionLocal()

    try:
        requested_date = date.fromisoformat(appointment_date)

        slots = get_available_slots(
            db=db,
            doctor_id=UUID(str(doctor_id)),
            clinic_id=UUID(str(clinic_id)),
            appointment_date=requested_date,
        )

        formatted_slots = [
            {
                "start_at": slot["start_at"].isoformat(),
                "end_at": slot["end_at"].isoformat(),
            }
            for slot in slots
        ]

        if not formatted_slots:
            return {
                "response": (
                    f"No available appointment slots were found "
                    f"for {requested_date.strftime('%d %B %Y')}. "
                    "Would you like to check another date?"
                ),
                "tool_result": {
                    "available_slots": [],
                },
                "error": None,
            }

        slot_details = "\n".join(
            f"- {slot['start_at']} to {slot['end_at']}"
            for slot in formatted_slots
        )

        return {
            "response": (
                f"Here are the available appointment slots "
                f"for {requested_date.strftime('%d %B %Y')}:\n"
                f"{slot_details}"
            ),
            "tool_result": {
                "available_slots": formatted_slots,
            },
            "error": None,
        }

    except ValueError:
        return {
            "response": (
                "The doctor ID or appointment date is invalid. "
                "Please provide valid details."
            ),
            "tool_result": None,
            "error": "Invalid doctor ID or appointment date.",
        }

    except HTTPException as exc:
        return {
            "response": (
                "I couldn't retrieve availability for that doctor "
                "and date. Please check the details and try again."
            ),
            "tool_result": None,
            "error": str(exc.detail),
        }

    except Exception:
        return {
            "response": (
                "I'm sorry, I couldn't retrieve appointment "
                "availability right now. Please try again."
            ),
            "tool_result": None,
            "error": "Availability retrieval failed.",
        }

    finally:
        db.close()

def prepare_booking_confirmation(state: ReceptionistState) -> dict:
    """
    Resolve doctor details, validate appointment time,
    and prepare patient confirmation.
    Does not create an appointment.
    """

    if state.get("user_role") != "patient":
        return {
            "response": "Only authenticated patients can book appointments.",
            "requires_confirmation": False,
            "confirmation_status": "rejected",
            "error": "Patient role required.",
        }

    clinic_id = state.get("clinic_id")
    doctor_name = state.get("doctor_name")
    start_at = state.get("appointment_start_at")

    if not clinic_id:
        return {
            "response": "I couldn't identify your clinic. Please try again.",
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "error": "Missing clinic context.",
        }

    if not doctor_name:
        return {
            "response": "Which doctor would you like to book with?",
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "error": None,
        }

    if not start_at:
        return {
            "response": (
                f"Which date and time would you prefer "
                f"for an appointment with {doctor_name}?"
            ),
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "error": None,
        }

    db = SessionLocal()

    try:
        # Remove the optional Dr. prefix before searching.
        clean_doctor_name = doctor_name.strip()

        if clean_doctor_name.lower().startswith("dr."):
            clean_doctor_name = clean_doctor_name[3:].strip()

        doctors = search_doctors(
            db=db,
            clinic_id=UUID(str(clinic_id)),
            doctor_name=clean_doctor_name,
        )

        if not doctors:
            return {
                "response": (
                    f"I couldn't find an active doctor named "
                    f"{doctor_name} in this clinic."
                ),
                "requires_confirmation": False,
                "confirmation_status": "not_required",
                "error": None,
            }

        if len(doctors) > 1:
            doctor_options = "\n".join(
                f"- {doctor['doctor_name']} "
                f"({doctor['specialisation']})"
                for doctor in doctors
            )

            return {
                "response": (
                    "I found multiple matching doctors. "
                    "Please specify which one you prefer:\n"
                    f"{doctor_options}"
                ),
                "requires_confirmation": False,
                "confirmation_status": "not_required",
                "error": None,
            }

        doctor = doctors[0]

        requested_start = datetime.fromisoformat(start_at)

        duration = doctor["appointment_duration_minutes"]

        requested_end = requested_start + timedelta(
            minutes=duration
        )

        payload = AppointmentCreate(
            doctor_id=UUID(doctor["doctor_id"]),
            start_at=requested_start,
            end_at=requested_end,
        )

        return {
            "doctor_id": doctor["doctor_id"],
            "doctor_name": doctor["doctor_name"],
            "appointment_date": payload.start_at.date().isoformat(),
            "appointment_start_at": payload.start_at.isoformat(),
            "appointment_end_at": payload.end_at.isoformat(),
            "requires_confirmation": True,
            "confirmation_status": "pending",
            "tool_result": {
                "booking_request": {
                    "doctor_id": str(payload.doctor_id),
                    "start_at": payload.start_at.isoformat(),
                    "end_at": payload.end_at.isoformat(),
                }
            },
            "response": (
                "Please confirm your appointment:\n"
                f"Doctor: {doctor['doctor_name']}\n"
                f"Specialisation: {doctor['specialisation']}\n"
                f"Start: {payload.start_at.isoformat()}\n"
                f"End: {payload.end_at.isoformat()}\n\n"
                "Would you like me to proceed with this booking?"
            ),
            "error": None,
        }

    except (ValueError, TypeError):
        return {
            "response": (
                "The appointment date or time is invalid. "
                "Please provide a valid future date and time."
            ),
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "error": "Invalid appointment details.",
        }

    finally:
        db.close()

def request_booking_confirmation(state: ReceptionistState) -> dict:
    """
    Pause the workflow and wait for trusted confirmation
    from the backend.
    """

    confirmation = interrupt({
        "type": "booking_confirmation",
        "message": state.get("response"),
        "booking_request": state.get("tool_result", {}).get(
            "booking_request"
        ),
    })

    if confirmation is True:
        return {
            "confirmation_status": "confirmed",
            "requires_confirmation": False,
            "response": "Your confirmation has been received. Proceeding with the booking.",
            "error": None,
        }

    return {
        "confirmation_status": "rejected",
        "requires_confirmation": False,
        "response": "Your appointment booking request has been cancelled.",
        "error": None,
    }

def execute_booking(
    state: ReceptionistState,
    session_factory=SessionLocal,
) -> dict:
    """
    Execute an appointment booking after explicit patient confirmation.
    Uses the existing appointment service for validation,
    idempotency, audit logging, and transaction management.
    """

    if state.get("confirmation_status") != "confirmed":
        return {
            "response": "Booking was not confirmed.",
            "error": "Patient confirmation required.",
            "appointment_created": False,
        }

    user_id = state.get("user_id")
    clinic_id = state.get("clinic_id")
    idempotency_key = state.get("idempotency_key")
    booking_request = state.get("tool_result", {}).get(
        "booking_request"
    )

    if not all([user_id, clinic_id, idempotency_key, booking_request]):
        return {
            "response": "Unable to process your booking. Please try again.",
            "error": "Incomplete booking workflow state.",
            "appointment_created": False,
        }

    db = session_factory()

    try:
        # Load the patient from the trusted database identity.
        patient = db.scalar(
            select(User).where(
                User.id == UUID(user_id),
                User.clinic_id == UUID(clinic_id),
                User.is_active.is_(True),
                User.role == "patient",
            )
        )

        if patient is None:
            return {
                "response": "Your patient account could not be verified.",
                "error": "Patient authentication or clinic validation failed.",
                "appointment_created": False,
            }

        payload = AppointmentCreate(
            doctor_id=booking_request["doctor_id"],
            start_at=datetime.fromisoformat(
                booking_request["start_at"]
            ),
            end_at=datetime.fromisoformat(
                booking_request["end_at"]
            ),
        )

        appointment = create_appointment(
            db=db,
            current_user=patient,
            payload=payload,
            idempotency_key=idempotency_key,
        )

        return {
            "appointment_id": str(appointment.id),
            "appointment_created": True,
            "confirmation_status": "confirmed",
            "response": (
                "Your appointment has been successfully booked.\n"
                f"Appointment ID: {appointment.id}\n"
                f"Status: {appointment.status}"
            ),
            "error": None,
        }

    except HTTPException as exc:
        return {
            "appointment_created": False,
            "confirmation_status": "confirmed",
            "response": str(exc.detail),
            "error": str(exc.detail),
        }

    except Exception:
        return {
            "appointment_created": False,
            "confirmation_status": "confirmed",
            "response": (
                "We couldn't complete your booking due to an "
                "unexpected error. Please contact the clinic."
            ),
            "error": "Unexpected booking execution error.",
        }

    finally:
        db.close()


def prepare_cancellation_confirmation(
    state: ReceptionistState,
    session_factory=SessionLocal,
) -> dict:
    """
    Retrieve and validate the patient's appointment
    before requesting cancellation confirmation.
    """

    if state.get("user_role") != "patient":
        return {
            "error": "Only patients can cancel appointments.",
            "response": "Patient access is required to cancel an appointment.",
            "requires_confirmation": False,
        }

    appointment_id = state.get("appointment_id")
    user_id = state.get("user_id")
    clinic_id = state.get("clinic_id")

    if not appointment_id or not user_id or not clinic_id:
        return {
            "error": "Required cancellation details are missing.",
            "response": "I need your appointment details before proceeding.",
            "requires_confirmation": False,
        }

    db = session_factory()

    try:
        patient = db.scalar(
            select(User).where(
                User.id == UUID(user_id),
                User.clinic_id == UUID(clinic_id),
                User.role == "patient",
                User.is_active.is_(True),
            )
        )

        if patient is None:
            return {
                "error": "Authenticated patient could not be verified.",
                "response": "I couldn't verify your patient account.",
                "requires_confirmation": False,
            }

        from app.models.appointments.appointment import Appointment

        appointment = db.scalar(
            select(Appointment).where(
                Appointment.id == UUID(appointment_id),
                Appointment.patient_id == patient.id,
                Appointment.clinic_id == patient.clinic_id,
            )
        )

        if appointment is None:
            return {
                "error": "Appointment not found.",
                "response": "I couldn't find that appointment in your account.",
                "requires_confirmation": False,
            }

        if appointment.status not in ("pending", "confirmed"):
            return {
                "error": "Appointment cannot be cancelled.",
                "response": (
                    f"This appointment has status "
                    f"'{appointment.status}' and cannot be cancelled."
                ),
                "requires_confirmation": False,
            }

        if appointment.start_at <= datetime.now(appointment.start_at.tzinfo):
         return {
        "error": "Appointment is in the past or has already started.",
        "response": "Past or ongoing appointments cannot be cancelled.",
        "requires_confirmation": False,
    }

        return {
            "appointment_id": str(appointment.id),
            "tool_result": {
                "appointment_id": str(appointment.id),
                "doctor_id": str(appointment.doctor_id),
                "start_at": appointment.start_at.isoformat(),
                "end_at": appointment.end_at.isoformat(),
                "status": appointment.status,
            },
            "requires_confirmation": True,
            "confirmation_status": "pending",
            "response": (
                "Please confirm cancellation of your appointment "
                f"scheduled for {appointment.start_at.isoformat()}. "
                "Do you want to proceed?"
            ),
            "error": None,
        }

    except (ValueError, TypeError):
        return {
            "error": "Invalid cancellation details.",
            "response": "The appointment details are invalid.",
            "requires_confirmation": False,
        }

    finally:
        db.close()

def prepare_rescheduling_confirmation(
    state: ReceptionistState,
    session_factory=SessionLocal,
) -> dict:
    """Validate a patient's rescheduling request before confirmation."""

    # 1. Validate patient role
    if state.get("user_role") != "patient":
        return {
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "response": "Only patients can reschedule appointments.",
            "error": "Patient role required.",
        }

    # 2. Read required state values
    appointment_id = state.get("appointment_id")
    user_id = state.get("user_id")
    clinic_id = state.get("clinic_id")
    doctor_id = state.get("doctor_id")
    start_at = state.get("appointment_start_at")
    end_at = state.get("appointment_end_at")

    if not all([
        appointment_id,
        user_id,
        clinic_id,
        doctor_id,
        start_at,
        end_at,
    ]):
        return {
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "response": (
                "I need the appointment ID, new doctor, "
                "and requested date and time to proceed."
            ),
            "error": "Missing rescheduling details.",
        }

    db = session_factory()

    try:
        # 3. Verify authenticated patient
        patient = db.scalar(
            select(User).where(
                User.id == UUID(user_id),
                User.clinic_id == UUID(clinic_id),
                User.role == "patient",
                User.is_active.is_(True),
            )
        )

        if patient is None:
            return {
                "requires_confirmation": False,
                "confirmation_status": "not_required",
                "response": "Your patient account could not be verified.",
                "error": "Patient not found or inactive.",
            }

        # 4. Verify appointment ownership
        from app.models.appointments.appointment import Appointment

        appointment = db.scalar(
            select(Appointment).where(
                Appointment.id == UUID(appointment_id),
                Appointment.patient_id == patient.id,
                Appointment.clinic_id == patient.clinic_id,
            )
        )

        if appointment is None:
            return {
                "requires_confirmation": False,
                "confirmation_status": "not_required",
                "response": "I couldn't find that appointment in your account.",
                "error": "Appointment not found.",
            }

        # 5. Verify appointment status
        if appointment.status not in ACTIVE_APPOINTMENT_STATUSES:
            return {
                "requires_confirmation": False,
                "confirmation_status": "not_required",
                "response": "This appointment cannot be rescheduled.",
                "error": "Appointment is not active.",
            }

        # 6. Reject appointments that have already started
        if appointment.start_at <= datetime.now(appointment.start_at.tzinfo):
            return {
                "requires_confirmation": False,
                "confirmation_status": "not_required",
                "response": "An appointment that has already started cannot be rescheduled.",
                "error": "Appointment has already started.",
            }

        # 7. Build and validate the requested new slot
        payload = AppointmentCreate(
            doctor_id=UUID(doctor_id),
            start_at=datetime.fromisoformat(start_at),
            end_at=datetime.fromisoformat(end_at),
        )

        doctor, start_utc, end_utc = validate_appointment_slot(
            db=db,
            current_user=patient,
            doctor_id=payload.doctor_id,
            start_at=payload.start_at,
            end_at=payload.end_at,
            exclude_appointment_id=appointment.id,
        )

        # 8. Prepare confirmation details
        return {
            "appointment_id": str(appointment.id),
            "tool_result": {
                "old_doctor_id": str(appointment.doctor_id),
                "old_start_at": appointment.start_at.isoformat(),
                "old_end_at": appointment.end_at.isoformat(),
                "new_doctor_id": str(doctor.id),
                "new_start_at": start_utc.isoformat(),
                "new_end_at": end_utc.isoformat(),
            },
            "requires_confirmation": True,
            "confirmation_status": "pending",
            # "workflow_action": "reschedule",
            "response": (
                "Your requested new appointment slot is available. "
                "Would you like me to reschedule your appointment "
                f"to {start_utc.isoformat()} with the requested doctor?"
            ),
            "error": None,
        }

    except HTTPException as exc:
        return {
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "response": str(exc.detail),
            "error": str(exc.detail),
        }

    except (ValueError, TypeError) as exc:
        return {
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "response": "The rescheduling details are invalid.",
            "error": str(exc),
        }

    finally:
        db.close()

def request_rescheduling_confirmation(
    state: ReceptionistState,
) -> dict:
    """Pause the workflow until the patient confirms or rejects rescheduling."""

    confirmation = interrupt({
        "action": "reschedule_appointment",
        "message": state.get("response"),
        "appointment_id": state.get("appointment_id"),
        "old_appointment": {
            "doctor_id": state["tool_result"]["old_doctor_id"],
            "start_at": state["tool_result"]["old_start_at"],
            "end_at": state["tool_result"]["old_end_at"],
        },
        "new_appointment": {
            "doctor_id": state["tool_result"]["new_doctor_id"],
            "start_at": state["tool_result"]["new_start_at"],
            "end_at": state["tool_result"]["new_end_at"],
        },
    })

    if confirmation is True:
        return {
            "confirmation_status": "confirmed",
            "requires_confirmation": False,
            "response": "Rescheduling confirmed. Processing your request.",
        }

    return {
        "confirmation_status": "rejected",
        "requires_confirmation": False,
        "response": "Rescheduling cancelled. Your existing appointment remains unchanged.",
    }

def execute_rescheduling(
    state: ReceptionistState,
    session_factory=SessionLocal,
) -> dict:
    """Execute the confirmed rescheduling request."""

    if state.get("confirmation_status") != "confirmed":
        return {
            "response": "Rescheduling was not confirmed.",
            "error": "Patient confirmation required.",
        }

    user_id = state.get("user_id")
    clinic_id = state.get("clinic_id")
    appointment_id = state.get("appointment_id")

    if not all([user_id, clinic_id, appointment_id]):
        return {
            "response": "Unable to process the rescheduling request.",
            "error": "Missing patient or appointment details.",
        }

    db = session_factory()

    try:
        patient = db.scalar(
            select(User).where(
                User.id == UUID(user_id),
                User.clinic_id == UUID(clinic_id),
                User.role == "patient",
                User.is_active.is_(True),
            )
        )

        if patient is None:
            return {
                "response": "Your patient account could not be verified.",
                "error": "Patient not found or inactive.",
            }

        payload = AppointmentCreate(
            doctor_id=UUID(state["doctor_id"]),
            start_at=datetime.fromisoformat(
                state["appointment_start_at"]
            ),
            end_at=datetime.fromisoformat(
                state["appointment_end_at"]
            ),
        )

        appointment = reschedule_appointment(
            db=db,
            current_user=patient,
            appointment_id=UUID(appointment_id),
            payload=payload,
        )

        return {
            "appointment_id": str(appointment.id),
            "tool_result": {
                "doctor_id": str(appointment.doctor_id),
                "start_at": appointment.start_at.isoformat(),
                "end_at": appointment.end_at.isoformat(),
                "status": appointment.status,
            },
            "response": "Your appointment has been successfully rescheduled.",
            "error": None,
            "appointment_created": False,
        }

    except HTTPException as exc:
        return {
            "response": str(exc.detail),
            "error": str(exc.detail),
        }

    except (ValueError, TypeError) as exc:
        return {
            "response": "The rescheduling details are invalid.",
            "error": str(exc),
        }

    finally:
        db.close()

def request_cancellation_confirmation(
    state: ReceptionistState,
) -> dict:
    """
    Pause the workflow until the patient confirms or rejects cancellation.
    """

    decision = interrupt(
        {
            "type": "cancellation_confirmation",
            "message": state.get("response"),
            "appointment": state.get("tool_result"),
        }
    )

    if decision is True:
        return {
            "confirmation_status": "confirmed",
            "response": "Cancellation confirmed. Processing your request.",
            "error": None,
        }

    return {
        "confirmation_status": "rejected",
        "requires_confirmation": False,
        "response": "Your appointment cancellation has been declined.",
        "error": None,
    }


def execute_cancellation(
    state: ReceptionistState,
    session_factory=SessionLocal,
) -> dict:
    """
    Execute cancellation after explicit patient confirmation.
    """

    if state.get("confirmation_status") != "confirmed":
        return {
            "error": "Cancellation has not been confirmed.",
            "response": "Cancellation was not confirmed.",
        }

    appointment_id = state.get("appointment_id")
    user_id = state.get("user_id")
    clinic_id = state.get("clinic_id")

    if not appointment_id or not user_id or not clinic_id:
        return {
            "error": "Required cancellation details are missing.",
            "response": "Unable to process the cancellation.",
        }

    db = session_factory()

    try:
        patient = db.scalar(
            select(User).where(
                User.id == UUID(user_id),
                User.clinic_id == UUID(clinic_id),
                User.role == "patient",
                User.is_active.is_(True),
            )
        )

        if patient is None:
            return {
                "error": "Patient account could not be verified.",
                "response": "Unable to verify your patient account.",
            }

        appointment = cancel_appointment(
            db=db,
            current_user=patient,
            appointment_id=UUID(appointment_id),
        )

        return {
            "tool_result": {
                "appointment_id": str(appointment.id),
                "status": appointment.status,
            },
            "requires_confirmation": False,
            "confirmation_status": "confirmed",
            "response": (
                "Your appointment has been successfully cancelled."
            ),
            "error": None,
        }

    except HTTPException as exc:
        return {
            "error": str(exc.detail),
            "response": str(exc.detail),
            "requires_confirmation": False,
        }

    except (ValueError, TypeError):
        return {
            "error": "Invalid cancellation details.",
            "response": "Unable to process the cancellation.",
            "requires_confirmation": False,
        }

    finally:
        db.close()


async def clinic_information_response(
    state: ReceptionistState,
    runtime: Runtime[ReceptionistContext],
) -> dict:
    """
    Retrieve clinic information through MCP using
    the authenticated clinic context.
    """

    clinic_id = state.get("clinic_id")

    if not clinic_id:
        return {
            "error": "Authenticated clinic context is missing.",
            "response": "I cannot retrieve clinic information right now.",
        }

    mcp_client = runtime.context.get("mcp_client")

    if mcp_client is None:
        return {
            "error": "MCP client is unavailable.",
            "response": "Clinic information is temporarily unavailable.",
        }

    message = state.get("user_message", "").lower()

    try:
        if any(word in message for word in [
            "specialisation", "specialization", "department"
        ]):
            result = await get_clinic_specialisations_tool(
                mcp_client=mcp_client,
                clinic_id=clinic_id,
            )

        elif any(word in message for word in [
            "holiday", "holidays", "closed"
        ]):
            result = await get_clinic_holidays_tool(
                mcp_client=mcp_client,
                clinic_id=clinic_id,
            )

        else:
            result = await get_clinic_information_tool(
                mcp_client=mcp_client,
                clinic_id=clinic_id,
            )

        if result.get("error"):
            return {
                "tool_result": result,
                "error": result["error"],
                "response": "I couldn't retrieve the requested clinic information.",
            }

        return {
            "tool_result": result,
            "error": None,
            "response": f"Here is the clinic information: {result}",
        }

    except Exception:
        return {
            "error": "MCP clinic information request failed.",
            "response": "I'm unable to retrieve clinic information right now.",
        }