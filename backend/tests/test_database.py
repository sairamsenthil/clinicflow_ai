
import uuid

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.clinic.clinic import Clinic
from app.models.clinic.doctor_schedule import DoctorSchedule


def test_connection_uses_test_database(test_engine):
    with test_engine.connect() as connection:
        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

    assert database_name == "clinicflow_test_db"


def test_clinic_setup_creates_valid_records(db_session, clinic_setup):
    assert clinic_setup["clinic"].id is not None
    assert clinic_setup["doctor"].id is not None
    assert clinic_setup["patient"].id is not None

    schedules = db_session.scalars(
        select(DoctorSchedule).where(
            DoctorSchedule.doctor_id == clinic_setup["doctor"].id
        )
    ).all()

    assert len(schedules) == 6


def test_session_commit_is_rolled_back_by_outer_transaction(test_engine):
    slug = f"rollback-test-{uuid.uuid4().hex[:8]}"

    with test_engine.connect() as connection:
        outer_transaction = connection.begin()

        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )

        session.add(
            Clinic(
                name="Rollback Test Clinic",
                slug=slug,
                timezone="Asia/Kolkata",
                is_active=True,
            )
        )

        session.commit()
        session.close()
        outer_transaction.rollback()

    with test_engine.connect() as connection:
        clinic_id = connection.scalar(
            select(Clinic.id).where(Clinic.slug == slug)
        )

    assert clinic_id is None