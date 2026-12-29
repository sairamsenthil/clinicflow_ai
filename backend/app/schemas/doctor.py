from uuid import UUID

from pydantic import BaseModel


class DoctorResponse(BaseModel):
    doctor_id: UUID
    doctor_name: str
    qualification: str | None = None
    specialisation: str | None = None
    appointment_duration_minutes: int


class SpecialisationResponse(BaseModel):
    specialisation_id: UUID
    name: str
    description: str | None = None
