 
from uuid import UUID, uuid4
from datetime import date, datetime, timedelta, timezone
import logging
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.types import interrupt
from langgraph.runtime import Runtime

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.clinic.clinic import Clinic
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

logger = logging.getLogger(__name__)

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
        description="Explicitly requested dental specialisation, or null."
    )

    doctor_name: str | None = Field(
        default=None,
        description="Full doctor name explicitly mentioned, or null."
    )

    appointment_date: str | None = Field(
        default=None,
        description=(
            "Requested appointment date in YYYY-MM-DD format. "
            "Extract the date even when no exact time is provided. "
            "Return null if no date is mentioned."
        ),
    )

    preferred_time_start: str | None = Field(
        default=None,
        description=(
            "Beginning of the requested time window in HH:MM format. "
            "For afternoon, use 13:00. For morning, use 09:00. "
            "Return null if no time preference is provided."
        ),
    )

    preferred_time_end: str | None = Field(
        default=None,
        description=(
            "End of the requested time window in HH:MM format. "
            "For afternoon, use 17:00. For morning, use 12:00. "
            "Return null if no time preference is provided."
        ),
    )

    appointment_start_at: str | None = Field(
        default=None,
        description=(
            "Exact requested appointment start datetime in ISO 8601 "
            "format with Asia/Kolkata timezone (+05:30). "
            "Return null when the patient has not specified an exact time."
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
    Identify patient intent and extract appointment details.
    Preserve previously collected information across follow-up messages.
    """

    workflow_action = state.get("workflow_action")

    # Handle a patient's selection from previously displayed slots.
    existing_tool_result = state.get("tool_result") or {}
    available_slots = existing_tool_result.get("available_slots") or []

    latest_message = state.get("user_message", "").strip()

    if available_slots:
        selected_slot = None

        # Handle numbered selection: 1, 2, 3, etc.
        if latest_message.isdigit():
            selected_index = int(latest_message) - 1

            if 0 <= selected_index < len(available_slots):
                selected_slot = available_slots[selected_index]

        # Handle selection by exact displayed start time.
        if selected_slot is None:
            normalized_message = latest_message.upper().replace(".", "").strip()

            for slot in available_slots:
                slot_start = datetime.fromisoformat(slot["start_at"])

                possible_times = {
                    slot_start.strftime("%I:%M %p").upper(),
                    slot_start.strftime("%H:%M"),
                }

                if normalized_message in possible_times:
                    selected_slot = slot
                    break

        if selected_slot is not None:
            return {
                "intent": "book_appointment",
                "doctor_name": state.get("doctor_name"),
                "specialisation_name": state.get("specialisation_name"),
                "appointment_date": state.get("appointment_date"),
                "preferred_time_start": state.get("preferred_time_start"),
                "preferred_time_end": state.get("preferred_time_end"),
                "appointment_start_at": selected_slot["start_at"],
                "error": None,
            }

    llm = get_llm().with_structured_output(IntentClassification) 

    classification_prompt = f"""
    Classify the patient's latest message into exactly one intent.

    Available intents:
    - policy_question
    - clinic_information
    - find_doctor
    - check_availability
    - book_appointment
    - reschedule_appointment
    - cancel_appointment
    - general_query
    - unknown

    Extract:
    - specialisation_name
    - doctor_name
    - appointment_date (YYYY-MM-DD)
    - preferred_time_start (HH:MM)
    - preferred_time_end (HH:MM)
    - appointment_start_at (ISO 8601 with +05:30)

    Rules:
    1. Never invent doctor names or specialisations.
    2. Extract only information explicitly provided or clearly
       implied by standard time expressions.
    3. If the patient says afternoon, use 13:00 to 17:00.
    4. If the patient says morning, use 09:00 to 12:00.
    5. If the patient says evening, use 17:00 to 18:00.
    6. If the patient provides a date without a time, extract
       appointment_date and leave time fields null.
    7. If the patient provides an exact time, extract
       appointment_start_at.
    8. Convert dates to YYYY-MM-DD.
    9. Convert times to 24-hour HH:MM.
    10. Never replace a previously collected value with null.
    11. If the latest message only provides a time preference,
        preserve the previously collected date and doctor.
    12. Use Asia/Kolkata timezone (+05:30) for exact datetimes.

    Previous booking information:
    Doctor: {state.get("doctor_name")}
    Specialisation: {state.get("specialisation_name")}
    Date: {state.get("appointment_date")}
    Preferred start: {state.get("preferred_time_start")}
    Preferred end: {state.get("preferred_time_end")}

    Latest patient message:
    {state["user_message"]}
    """

    try:
        result = llm.invoke(classification_prompt)

        intent = result.intent

        if workflow_action == "start_booking":
            intent = "book_appointment"
        elif workflow_action == "start_cancellation":
            intent = "cancel_appointment"

        return {
            "intent": intent,

            "specialisation_name": (
                result.specialisation_name
                if result.specialisation_name is not None
                else state.get("specialisation_name")
            ),

            "doctor_name": (
                result.doctor_name
                if result.doctor_name is not None
                else state.get("doctor_name")
            ),

            "appointment_date": (
                result.appointment_date
                if result.appointment_date is not None
                else state.get("appointment_date")
            ),

            "preferred_time_start": (
                result.preferred_time_start
                if result.preferred_time_start is not None
                else state.get("preferred_time_start")
            ),

            "preferred_time_end": (
                result.preferred_time_end
                if result.preferred_time_end is not None
                else state.get("preferred_time_end")
            ),

            "appointment_start_at": (
                result.appointment_start_at
                if result.appointment_start_at is not None
                else state.get("appointment_start_at")
            ),

            "error": None,
        }

    except Exception:
        return {
            "intent": (
                "book_appointment"
                if workflow_action == "start_booking"
                else "cancel_appointment"
                if workflow_action == "start_cancellation"
                else "unknown"
            ),
            "specialisation_name": state.get("specialisation_name"),
            "doctor_name": state.get("doctor_name"),
            "appointment_date": state.get("appointment_date"),
            "preferred_time_start": state.get("preferred_time_start"),
            "preferred_time_end": state.get("preferred_time_end"),
            "appointment_start_at": state.get("appointment_start_at"),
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
    Resolve doctor details and prepare either:
    1. Date + preferred time-window availability lookup.
    2. Exact appointment-time confirmation.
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
    appointment_date = state.get("appointment_date")
    preferred_time_start = state.get("preferred_time_start")
    preferred_time_end = state.get("preferred_time_end")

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

    if not start_at and not appointment_date:
        return {
            "response": (
                f"Which date would you prefer for an appointment "
                f"with {doctor_name}?"
            ),
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "error": None,
        }

    if not start_at and not (
        preferred_time_start and preferred_time_end
    ):
        return {
            "response": (
                f"What time window would you prefer on {appointment_date}? "
                "For example, morning or afternoon."
            ),
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "error": None,
        }

    db = SessionLocal()

    try:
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

        # Path 1: Date + preferred time window.
        # The validator will find matching available slots.
        if not start_at:
            return {
                "doctor_id": doctor["doctor_id"],
                "doctor_name": doctor["doctor_name"],
                "appointment_date": date.fromisoformat(
                    appointment_date
                ).isoformat(),
                "preferred_time_start": preferred_time_start,
                "preferred_time_end": preferred_time_end,
                "workflow_action": "start_booking",
                "requires_confirmation": False,
                "confirmation_status": "not_required",
                "tool_result": {
                    "booking_request": {
                        "doctor_id": doctor["doctor_id"],
                        "appointment_date": appointment_date,
                        "preferred_time_start": preferred_time_start,
                        "preferred_time_end": preferred_time_end,
                    }
                },
                "error": None,
            }

        # Path 2: Exact appointment time.
        requested_start = datetime.fromisoformat(str(start_at))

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
            "workflow_action": "start_booking",
            "idempotency_key": state.get("idempotency_key") or str(uuid4()),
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

def validate_requested_slot(
    state: ReceptionistState,
    session_factory=SessionLocal,
) -> dict:
    """
    Verify that the requested appointment start/end interval exactly
    matches an available slot returned by get_available_slots().
    Does not create an appointment or leak internal exceptions.
    """

    existing_response = state.get("response") or ""
    existing_error = state.get("error")
    existing_tool_result = dict(state.get("tool_result") or {})

    # Preserve upstream rejection/clarification outcomes from prepare_booking_confirmation.
    if (
        state.get("confirmation_status") == "rejected"
        or existing_error is not None
    ):
        return {
            "workflow_action": None,
            "idempotency_key": None,        
            "slot_available": False,
            "requires_confirmation": False,
            "confirmation_status": state.get("confirmation_status", "not_required"),
            "response": existing_response or "Unable to validate the requested appointment slot.",
            "error": existing_error,
        }

    clinic_id = state.get("clinic_id")
    doctor_id = state.get("doctor_id")
    start_at = state.get("appointment_start_at")
    end_at = state.get("appointment_end_at")
    appointment_date = state.get("appointment_date")
    preferred_time_start = state.get("preferred_time_start")
    preferred_time_end = state.get("preferred_time_end")

    if not clinic_id or not doctor_id:
        return {
            "workflow_action": None,
            "idempotency_key": None,
            "slot_available": False,
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "response": existing_response or "Please provide the doctor.",
            "error": existing_error,
        }

    if not start_at and not appointment_date:
        return {
            "workflow_action": None,
            "idempotency_key": None,
            "slot_available": False,
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "response": "Which date would you prefer for your appointment?",
            "error": existing_error,
        }

    if not start_at and not (
            preferred_time_start and preferred_time_end
        ):
        return {
                "workflow_action": None,
                "idempotency_key": None,
                "slot_available": False,
                "requires_confirmation": False,
                "confirmation_status": "not_required",
                "response": (
                    f"What time window would you prefer on {appointment_date}? "
                    "For example, morning or afternoon."
                ),
                "error": existing_error,
        }

    if start_at and not end_at:
        return {
                "workflow_action": None,
                "idempotency_key": None,
                "slot_available": False,
                "requires_confirmation": False,
                "confirmation_status": "not_required",
                "response": "Please provide a valid appointment start and end time.",
                "error": existing_error,
            }

    db = None

    try:    
        db = session_factory()
        parsed_clinic_id = UUID(str(clinic_id))
        parsed_doctor_id = UUID(str(doctor_id))

        requested_start = None
        requested_end = None

        if start_at:
            requested_start = datetime.fromisoformat(str(start_at))
            requested_end = datetime.fromisoformat(str(end_at))

            if (
                requested_start.tzinfo is None
                or requested_start.utcoffset() is None
                or requested_end.tzinfo is None
                or requested_end.utcoffset() is None
                or requested_start >= requested_end
            ):
                raise ValueError("Invalid timezone or time interval.")

        clinic = (
            db.query(Clinic)
            .filter(
                Clinic.id == parsed_clinic_id,
                Clinic.is_active.is_(True),
            )
            .first()
        )

        if clinic is not None:
            clinic_tz = ZoneInfo(clinic.timezone)
        else:
            clinic_tz = ZoneInfo("Asia/Kolkata")

        if requested_start is not None:
            requested_date = requested_start.astimezone(clinic_tz).date()
        else:
            requested_date = date.fromisoformat(str(appointment_date))

        available_slots = get_available_slots(
            db=db,
            doctor_id=parsed_doctor_id,
            clinic_id=parsed_clinic_id,
            appointment_date=requested_date,
        )
        # Handle date + preferred time-window booking requests.
        if requested_start is None:
            window_start = datetime.strptime(
                preferred_time_start, "%H:%M"
            ).time()

            window_end = datetime.strptime(
                preferred_time_end, "%H:%M"
            ).time()

            matching_slots = [
                slot
                for slot in available_slots
                if (
                    slot["start_at"].astimezone(clinic_tz).time().replace(tzinfo=None)
                    >= window_start
                    and
                    slot["end_at"].astimezone(clinic_tz).time().replace(tzinfo=None)
                    <= window_end
                )
            ]

            formatted_slots = [
                {
                    "start_at": slot["start_at"].isoformat(),
                    "end_at": slot["end_at"].isoformat(),
                }
                for slot in matching_slots
            ]

            if not formatted_slots:
                return {
                    "slot_available": False,
                    "requires_confirmation": False,
                    "confirmation_status": "not_required",
                    "tool_result": {
                        **existing_tool_result,
                        "available_slots": [],
                    },
                    "response": (
                        f"No available slots were found on "
                        f"{requested_date.strftime('%d %B %Y')} "
                        f"between {preferred_time_start} and "
                        f"{preferred_time_end}. "
                        "Would you like to try another time window?"
                    ),
                    "error": None,
                }

            slot_details = "\n".join(
                f"{index}. "
                f"{datetime.fromisoformat(slot['start_at']).strftime('%I:%M %p')} "
                f"to "
                f"{datetime.fromisoformat(slot['end_at']).strftime('%I:%M %p')}"
                for index, slot in enumerate(formatted_slots, start=1)
            )

            return {
                "slot_available": False,
                "requires_confirmation": False,
                "confirmation_status": "not_required",
                "tool_result": {
                    **existing_tool_result,
                    "available_slots": formatted_slots,
                },
                "response": (
                    f"Here are the available appointments for "
                    f"{requested_date.strftime('%d %B %Y')} "
                    f"between {preferred_time_start} and "
                    f"{preferred_time_end}:\n\n"
                    f"{slot_details}\n\n"
                    "Please select a slot by replying with its number "
                    "or start time. I will show you the appointment "
                    "details before booking."
                ),
                "error": None,
            } 

        requested_start_utc = requested_start.astimezone(timezone.utc)
        requested_end_utc = requested_end.astimezone(timezone.utc)

        matched_slot = next(
            (
                slot
                for slot in available_slots
                if slot["start_at"].astimezone(timezone.utc) == requested_start_utc
                and slot["end_at"].astimezone(timezone.utc) == requested_end_utc
            ),
            None,
        )

        if matched_slot is not None:
            booking_request = existing_tool_result.get("booking_request") or {
                "doctor_id": str(parsed_doctor_id),
                "start_at": requested_start.isoformat(),
                "end_at": requested_end.isoformat(),
            }

            updated_tool_result = {
                **existing_tool_result,
                "booking_request": booking_request,
            }

            confirm_message = (
                existing_response
                if existing_response and "confirm" in existing_response.lower()
                else (
                    "Your requested appointment slot is available. "
                    "Please confirm your appointment:\n"
                    f"Doctor: {state.get('doctor_name') or booking_request['doctor_id']}\n"
                    f"Start: {booking_request['start_at']}\n"
                    f"End: {booking_request['end_at']}\n\n"
                    "Would you like me to proceed with this booking?"
                )
            )

            return {
                "slot_available": True,
                "doctor_id": state.get("doctor_id") or str(parsed_doctor_id),
                "doctor_name": state.get("doctor_name"),
                "appointment_date": state.get("appointment_date") or requested_date.isoformat(),
                "appointment_start_at": state.get("appointment_start_at") or requested_start.isoformat(),
                "appointment_end_at": state.get("appointment_end_at") or requested_end.isoformat(),
                "requires_confirmation": True,
                "confirmation_status": "pending",
                "tool_result": updated_tool_result,
                "response": confirm_message,
                "error": None,
            }

        formatted_alternatives = [
            {
                "start_at": slot["start_at"].isoformat(),
                "end_at": slot["end_at"].isoformat(),
            }
            for slot in available_slots
        ]

        if formatted_alternatives:
            suggestions = "\n".join(
                f"- {slot['start_at']} to {slot['end_at']}"
                for slot in formatted_alternatives[:5]
            )
            unavailable_response = (
                "The requested appointment slot is not available. "
                f"Here are some alternative available slots for "
                f"{requested_date.strftime('%d %B %Y')}:\n"
                f"{suggestions}\n\n"
                "Please choose one of these slots or ask about another date."
            )
        else:
            unavailable_response = (
                "The requested appointment slot is not available, and there are "
                f"no open slots for {requested_date.strftime('%d %B %Y')} "
                "(the doctor may be on leave, off schedule, fully booked, or the "
                "clinic may be closed for a holiday). Would you like to check another date?"
            )

        return {
            "slot_available": False,
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "tool_result": {
                "available_slots": formatted_alternatives,
            },
            "workflow_action": None,
            "idempotency_key": None,
            "response": unavailable_response,
            "error": None,
        }

    except (ValueError, TypeError):
        return {
            "workflow_action": None,
            "idempotency_key": None,
            "slot_available": False,
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "response": (
                "The requested appointment details are invalid. "
                "Please provide a valid future start and end time with timezone information."
            ),
            "error": "Invalid appointment slot details.",
        }

    except HTTPException as exc:
        return {
            "workflow_action": None,
            "idempotency_key": None,
            "slot_available": False,
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "response": str(exc.detail),
            "error": str(exc.detail),
        }

    except Exception:
        logger.exception("Slot availability validation failed")
        return {
            "workflow_action": None,
            "idempotency_key": None,
            "slot_available": False,
            "requires_confirmation": False,
            "confirmation_status": "not_required",
            "response": (
                "I'm sorry, I couldn't verify appointment slot availability "
                "right now. Please try again."
            ),
            "error": "Slot validation failed.",
        }

    finally:
     if db is not None:
        db.close()

def _clear_booking_workflow_state() -> dict:
    """Clear transient booking workflow state after a terminal outcome."""
    return {
        "workflow_action": None,
        "requires_confirmation": False,
    }
    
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
            "response": (
                "Your confirmation has been received. "
                "Proceeding with the booking."
            ),
            "error": None,
        }

    return {
        **_clear_booking_workflow_state(),
        "confirmation_status": "rejected",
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
            **_clear_booking_workflow_state(),
            "confirmation_status": "rejected",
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
            **_clear_booking_workflow_state(),
            "confirmation_status": "failed",
            "response": "Unable to process your booking. Please try again.",
            "error": "Incomplete booking workflow state.",
            "appointment_created": False,
        }

    db = None

    try:
        db = session_factory()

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
                **_clear_booking_workflow_state(),
                "confirmation_status": "failed",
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
            **_clear_booking_workflow_state(),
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
            **_clear_booking_workflow_state(),
            "appointment_created": False,
            "confirmation_status": "failed",
            "response": str(exc.detail),
            "error": str(exc.detail),
        }

    except Exception:
        return {
            **_clear_booking_workflow_state(),
            "appointment_created": False,
            "confirmation_status": "failed",
            "response": (
                "We couldn't complete your booking due to an "
                "unexpected error. Please contact the clinic."
            ),
            "error": "Unexpected booking execution error.",
        }

    finally:
        if db is not None:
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