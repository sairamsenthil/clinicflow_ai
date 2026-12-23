
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class PatientRegistration(BaseModel):
    clinic_id: UUID
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    clinic_id: UUID
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    clinic_id: UUID
    full_name: str
    email: EmailStr
    role: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
