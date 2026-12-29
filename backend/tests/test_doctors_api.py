from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_current_user, get_db
from app.api.v1.doctors import router as doctors_router
from app.models.clinic.clinic import Clinic
from app.models.clinic.doctor import Doctor
from app.models.clinic.specialisation import Specialisation


def _build_client(db_session, current_user):
    app = FastAPI()
    app.include_router(doctors_router, prefix="/api/v1")

    def override_get_db():
        yield db_session

    def override_get_current_user():
        return current_user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return TestClient(app)


def test_list_doctors_returns_only_active_clinic_doctors(db_session, clinic_setup):
    # Add an inactive doctor in the same clinic.
    inactive = Doctor(
        clinic_id=clinic_setup["clinic"].id,
        specialisation_id=clinic_setup["specialisation"].id,
        full_name="Inactive Doctor",
        appointment_duration_minutes=30,
        is_active=False,
    )
    # Add another clinic with its own active doctor.
    other_clinic = Clinic(
        name="Other Dental Clinic",
        slug=f"other-{uuid4().hex[:8]}",
        timezone="Asia/Kolkata",
        is_active=True,
    )
    db_session.add_all([inactive, other_clinic])
    db_session.flush()

    other_spec = Specialisation(
        clinic_id=other_clinic.id,
        name="Orthodontics",
    )
    db_session.add(other_spec)
    db_session.flush()

    other_doctor = Doctor(
        clinic_id=other_clinic.id,
        specialisation_id=other_spec.id,
        full_name="Other Clinic Doctor",
        appointment_duration_minutes=45,
        is_active=True,
    )
    db_session.add(other_doctor)
    db_session.flush()

    client = _build_client(db_session, clinic_setup["patient"])
    res = client.get("/api/v1/doctors/")

    assert res.status_code == 200
    body = res.json()
    assert len(body) == 1
    assert body[0]["doctor_id"] == str(clinic_setup["doctor"].id)
    assert body[0]["doctor_name"] == clinic_setup["doctor"].full_name
    assert body[0]["specialisation"] == "General Dentistry"
    assert body[0]["appointment_duration_minutes"] == 30


def test_list_doctors_filters_by_name_and_specialisation(db_session, clinic_setup):
    ortho = Specialisation(
        clinic_id=clinic_setup["clinic"].id,
        name="Orthodontics",
    )
    db_session.add(ortho)
    db_session.flush()

    dr_mehta = Doctor(
        clinic_id=clinic_setup["clinic"].id,
        specialisation_id=ortho.id,
        full_name="Dr. Priya Mehta",
        qualification="MDS Orthodontics",
        appointment_duration_minutes=45,
        is_active=True,
    )
    db_session.add(dr_mehta)
    db_session.flush()

    client = _build_client(db_session, clinic_setup["patient"])

    by_name = client.get("/api/v1/doctors/?q=Mehta")
    assert by_name.status_code == 200
    assert [d["doctor_name"] for d in by_name.json()] == ["Dr. Priya Mehta"]

    by_spec = client.get("/api/v1/doctors/?specialisation=Orthodontics")
    assert by_spec.status_code == 200
    assert [d["doctor_name"] for d in by_spec.json()] == ["Dr. Priya Mehta"]

    mismatch = client.get("/api/v1/doctors/?q=Mehta&specialisation=General")
    assert mismatch.status_code == 200
    assert mismatch.json() == []


def test_list_specialisations_scoped_to_clinic(db_session, clinic_setup):
    ortho = Specialisation(
        clinic_id=clinic_setup["clinic"].id,
        name="Orthodontics",
        description="Braces and aligners",
    )
    other_clinic = Clinic(
        name="External Clinic",
        slug=f"ext-{uuid4().hex[:8]}",
        timezone="Asia/Kolkata",
        is_active=True,
    )
    db_session.add_all([ortho, other_clinic])
    db_session.flush()

    db_session.add(
        Specialisation(
            clinic_id=other_clinic.id,
            name="Prosthodontics",
        )
    )
    db_session.flush()

    client = _build_client(db_session, clinic_setup["patient"])
    res = client.get("/api/v1/doctors/specialisations")

    assert res.status_code == 200
    names = [item["name"] for item in res.json()]
    assert names == ["General Dentistry", "Orthodontics"]
