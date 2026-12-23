
from datetime import date, datetime, timezone
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AppointmentCreate(BaseModel):
    doctor_id: UUID
    start_at: datetime
    end_at: datetime

    @model_validator(mode="after")
    def validate_appointment_time(self):
        if self.start_at.tzinfo is None or self.start_at.utcoffset() is None:
            raise ValueError("start_at must include timezone information.")

        if self.end_at.tzinfo is None or self.end_at.utcoffset() is None:
            raise ValueError("end_at must include timezone information.")

        if self.start_at >= self.end_at:
            raise ValueError("Appointment end time must be after start time.")

        if self.start_at <= datetime.now(timezone.utc):
            raise ValueError("Appointment must be scheduled in the future.")

        return self


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    clinic_id: UUID
    patient_id: UUID
    doctor_id: UUID
    start_at: datetime
    end_at: datetime
    status: str
    created_at: datetime

class AvailabilitySlotResponse(BaseModel):
    start_at: datetime
    end_at: datetime