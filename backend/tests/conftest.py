from contextlib import asynccontextmanager

import pytest
from datetime import date, datetime, time, timedelta, timezone
import uuid
from fastapi.testclient import TestClient

from app.main import app
from app.api.v1.dependencies import get_db, get_current_user

from app.models.clinic.clinic import Clinic
from app.models.clinic.specialisation import Specialisation
from app.models.clinic.doctor import Doctor
from app.models.clinic.doctor_schedule import DoctorSchedule
from app.models.users.user import User
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings

@pytest.fixture(scope="session")
def test_engine():
    database_url = settings.TEST_DATABASE_URL

    if not database_url:
        raise RuntimeError("TEST_DATABASE_URL is required.")

    database_name = make_url(database_url).database

    if database_name != "clinicflow_test_db":
        raise RuntimeError(
            "Tests can only run against clinicflow_test_db."
        )

    engine = create_engine(
        database_url,
        pool_pre_ping=True,
    )

    yield engine

    engine.dispose()


@pytest.fixture
def db_session(test_engine):
    connection = test_engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
    )

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()

@pytest.fixture
def clinic_setup(db_session):
    clinic = Clinic(
        name="Test Dental Clinic",
        slug=f"test-clinic-{uuid.uuid4().hex[:8]}",
        timezone="Asia/Kolkata",
        is_active=True,
    )
    db_session.add(clinic)
    db_session.flush()

    specialisation = Specialisation(
        clinic_id=clinic.id,
        name="General Dentistry",
    )
    db_session.add(specialisation)
    db_session.flush()

    doctor = Doctor(
        clinic_id=clinic.id,
        specialisation_id=specialisation.id,
        full_name="Test Doctor",
        appointment_duration_minutes=30,
        is_active=True,
    )
    db_session.add(doctor)
    db_session.flush()

    patient = User(
        clinic_id=clinic.id,
        full_name="Test Patient",
        email=f"patient-{uuid.uuid4().hex[:8]}@example.com",
        password_hash="test-only-password-hash",
        role="patient",
        is_active=True,
    )
    db_session.add(patient)
    db_session.flush()

    # Schedule: Monday to Saturday, 09:00–17:00.
    for weekday in range(6):
        db_session.add(
            DoctorSchedule(
                doctor_id=doctor.id,
                weekday=weekday,
                start_time=time(9, 0),
                end_time=time(17, 0),
                is_active=True,
            )
        )

    db_session.flush()

    return {
        "clinic": clinic,
        "specialisation": specialisation,
        "doctor": doctor,
        "patient": patient,
    }

@pytest.fixture
def api_client(db_session, clinic_setup):
    def override_get_db():
        yield db_session

    def override_get_current_user():
        return clinic_setup["patient"]

    original_overrides = app.dependency_overrides.copy()
    original_lifespan = app.router.lifespan_context
    missing_state = object()
    original_mcp_client = getattr(app.state, "mcp_client", missing_state)
    original_graph = getattr(app.state, "receptionist_graph", missing_state)

    @asynccontextmanager
    async def test_lifespan(_app):
        yield

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = (
        override_get_current_user
    )
    app.router.lifespan_context = test_lifespan
    app.state.mcp_client = object()

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.router.lifespan_context = original_lifespan
        if original_mcp_client is missing_state:
            if hasattr(app.state, "mcp_client"):
                delattr(app.state, "mcp_client")
        else:
            app.state.mcp_client = original_mcp_client
        if original_graph is missing_state:
            if hasattr(app.state, "receptionist_graph"):
                delattr(app.state, "receptionist_graph")
        else:
            app.state.receptionist_graph = original_graph
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)