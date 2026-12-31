from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import uuid4

from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.api.v1.dependencies import (
    get_db,
    require_patient,
    require_admin,
)

import jwt
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.v1.dependencies import get_db
from app.core.config import settings
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)
from app.models.users.user import User


@pytest.fixture
def auth_client(db_session):
    """Test client that uses real JWT authentication."""

    def override_get_db():
        yield db_session

    original_overrides = app.dependency_overrides.copy()
    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def test_lifespan(_app):
        yield

    app.dependency_overrides[get_db] = override_get_db
    app.router.lifespan_context = test_lifespan

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.router.lifespan_context = original_lifespan
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


# --------------------------------------------------
# Password security
# --------------------------------------------------

def test_hash_password_returns_different_value():
    password = "StrongPassword123!"

    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("StrongPassword123!")

    assert not verify_password("WrongPassword123!", hashed)


# --------------------------------------------------
# Patient registration
# --------------------------------------------------

def test_register_patient_success(api_client, clinic_setup):
    response = api_client.post(
        "/api/v1/auth/register",
        json={
            "clinic_id": str(clinic_setup["clinic"].id),
            "full_name": "New Patient",
            "email": "NEW.PATIENT@EXAMPLE.COM",
            "phone": "9876543210",
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "new.patient@example.com"
    assert data["user"]["full_name"] == "New Patient"
    assert data["user"]["role"] == "patient"


def test_register_patient_unknown_clinic(api_client):
    response = api_client.post(
        "/api/v1/auth/register",
        json={
            "clinic_id": str(uuid4()),
            "full_name": "New Patient",
            "email": "newpatient@example.com",
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 404


def test_register_patient_duplicate_email(api_client, clinic_setup):
    patient = clinic_setup["patient"]

    response = api_client.post(
        "/api/v1/auth/register",
        json={
            "clinic_id": str(patient.clinic_id),
            "full_name": "Duplicate Patient",
            "email": patient.email,
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 409


def test_register_patient_rejects_short_password(
    api_client,
    clinic_setup,
):
    response = api_client.post(
        "/api/v1/auth/register",
        json={
            "clinic_id": str(clinic_setup["clinic"].id),
            "full_name": "New Patient",
            "email": "newpatient@example.com",
            "password": "short",
        },
    )

    assert response.status_code == 422


# --------------------------------------------------
# Login
# --------------------------------------------------

def test_login_success(api_client, db_session, clinic_setup):
    patient = clinic_setup["patient"]
    patient.password_hash = hash_password("StrongPassword123!")
    db_session.flush()

    response = api_client.post(
        "/api/v1/auth/login",
        json={
            "clinic_id": str(patient.clinic_id),
            "email": patient.email,
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 200
    assert response.json()["access_token"]
    assert response.json()["user"]["id"] == str(patient.id)


def test_login_wrong_password(api_client, db_session, clinic_setup):
    patient = clinic_setup["patient"]
    patient.password_hash = hash_password("StrongPassword123!")
    db_session.flush()

    response = api_client.post(
        "/api/v1/auth/login",
        json={
            "clinic_id": str(patient.clinic_id),
            "email": patient.email,
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401


def test_login_unknown_email(api_client, clinic_setup):
    response = api_client.post(
        "/api/v1/auth/login",
        json={
            "clinic_id": str(clinic_setup["clinic"].id),
            "email": "unknown@example.com",
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 401


def test_login_inactive_user(api_client, db_session, clinic_setup):
    patient = clinic_setup["patient"]
    patient.password_hash = hash_password("StrongPassword123!")
    patient.is_active = False
    db_session.flush()

    response = api_client.post(
        "/api/v1/auth/login",
        json={
            "clinic_id": str(patient.clinic_id),
            "email": patient.email,
            "password": "StrongPassword123!",
        },
    )

    assert response.status_code == 401


# --------------------------------------------------
# JWT token creation and authentication
# --------------------------------------------------

def test_create_access_token_contains_expected_claims(clinic_setup):
    patient = clinic_setup["patient"]

    token = create_access_token(patient.id)

    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        issuer=settings.JWT_ISSUER,
        options={"verify_exp": False},
    )

    assert payload["sub"] == str(patient.id)
    assert payload["iss"] == settings.JWT_ISSUER
    assert payload["type"] == "access"
    assert "iat" in payload


def test_profile_with_valid_token(auth_client, clinic_setup):
    patient = clinic_setup["patient"]
    token = create_access_token(patient.id)

    response = auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(patient.id)


def test_profile_without_token(auth_client):
    response = auth_client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_profile_with_invalid_token(auth_client):
    response = auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.token.value"},
    )

    assert response.status_code == 401


def test_profile_with_wrong_issuer(auth_client, clinic_setup):
    patient = clinic_setup["patient"]

    token = jwt.encode(
        {
            "sub": str(patient.id),
            "iss": "wrong-issuer",
            "iat": datetime.now(timezone.utc),
            "type": "access",
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )

    response = auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_profile_with_wrong_token_type(auth_client, clinic_setup):
    patient = clinic_setup["patient"]

    token = jwt.encode(
        {
            "sub": str(patient.id),
            "iss": settings.JWT_ISSUER,
            "iat": datetime.now(timezone.utc),
            "type": "refresh",
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )

    response = auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_profile_with_nonexistent_user(auth_client):
    token = create_access_token(uuid4())

    response = auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_profile_with_inactive_user(
    auth_client,
    db_session,
    clinic_setup,
):
    patient = clinic_setup["patient"]
    token = create_access_token(patient.id)

    patient.is_active = False
    db_session.flush()

    response = auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


# --------------------------------------------------
# Dependency and role authorization tests
# --------------------------------------------------

def test_get_db_closes_session():
    mock_db = MagicMock()

    with patch(
        "app.api.v1.dependencies.SessionLocal",
        return_value=mock_db,
    ):
        generator = get_db()

        assert next(generator) is mock_db

        with pytest.raises(StopIteration):
            next(generator)

    mock_db.close.assert_called_once()


def test_require_patient_accepts_patient(clinic_setup):
    patient = clinic_setup["patient"]

    assert require_patient(patient) is patient


def test_require_patient_rejects_admin(clinic_setup):
    admin = MagicMock()
    admin.role = "admin"

    with pytest.raises(HTTPException) as exc:
        require_patient(admin)

    assert exc.value.status_code == 403


def test_require_admin_accepts_admin():
    admin = MagicMock()
    admin.role = "admin"

    assert require_admin(admin) is admin


def test_require_admin_rejects_patient(clinic_setup):
    patient = clinic_setup["patient"]

    with pytest.raises(HTTPException) as exc:
        require_admin(patient)

    assert exc.value.status_code == 403


# --------------------------------------------------
# Unexpected registration database error
# --------------------------------------------------

def test_register_patient_reraises_unexpected_integrity_error(
    api_client,
    clinic_setup,
):
    with patch(
        "app.api.v1.auth.Session.commit",
        side_effect=IntegrityError(
            "unexpected constraint",
            {},
            Exception("database error"),
        ),
    ):
        with pytest.raises(IntegrityError):
            api_client.post(
                "/api/v1/auth/register",
                json={
                    "clinic_id": str(clinic_setup["clinic"].id),
                    "full_name": "Unexpected Error Patient",
                    "email": "unexpected@example.com",
                    "password": "StrongPassword123!",
                },
            )
            