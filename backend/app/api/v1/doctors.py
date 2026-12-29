from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_user, get_db
from app.models.users.user import User
from app.schemas.doctor import DoctorResponse, SpecialisationResponse
from app.services.clinics.clinic_service import get_clinic_specialisations
from app.services.doctors.doctor_service import search_doctors

router = APIRouter(
    prefix="/doctors",
    tags=["Doctors"],
)


@router.get(
    "/",
    response_model=list[DoctorResponse],
    status_code=status.HTTP_200_OK,
)
def list_doctors(
    q: str | None = Query(default=None, max_length=150),
    specialisation: str | None = Query(default=None, max_length=150),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return search_doctors(
        db=db,
        clinic_id=current_user.clinic_id,
        specialisation_name=specialisation or None,
        doctor_name=q or None,
    )


@router.get(
    "/specialisations",
    response_model=list[SpecialisationResponse],
    status_code=status.HTTP_200_OK,
)
def list_specialisations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_clinic_specialisations(
        db=db,
        clinic_id=current_user.clinic_id,
    )
