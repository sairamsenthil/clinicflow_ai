
"""enforce appointment tenant isolation

Revision ID: 9606032d2fbd
Revises: 65d2c5aa80b8
Create Date: 2026-12-19 19:07:35.598795

"""
from typing import Sequence, Union

from alembic import op


revision: str = "9606032d2fbd"
down_revision: Union[str, Sequence[str], None] = "65d2c5aa80b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Remove the existing independent foreign keys.
    op.drop_constraint(
        op.f("appointments_doctor_id_fkey"),
        "appointments",
        type_="foreignkey",
    )

    op.drop_constraint(
        op.f("appointments_patient_id_fkey"),
        "appointments",
        type_="foreignkey",
    )

    # 2. Create referenced composite unique constraints first.
    op.create_unique_constraint(
        "uq_doctors_clinic_id_id",
        "doctors",
        ["clinic_id", "id"],
    )

    op.create_unique_constraint(
        "uq_users_clinic_id_id",
        "users",
        ["clinic_id", "id"],
    )

    # 3. Enforce appointment -> doctor clinic consistency.
    op.create_foreign_key(
        "fk_appointments_clinic_doctor",
        "appointments",
        "doctors",
        ["clinic_id", "doctor_id"],
        ["clinic_id", "id"],
    )

    # 4. Enforce appointment -> patient clinic consistency.
    op.create_foreign_key(
        "fk_appointments_clinic_patient",
        "appointments",
        "users",
        ["clinic_id", "patient_id"],
        ["clinic_id", "id"],
    )


def downgrade() -> None:
    # 1. Remove the composite foreign keys.
    op.drop_constraint(
        "fk_appointments_clinic_patient",
        "appointments",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_appointments_clinic_doctor",
        "appointments",
        type_="foreignkey",
    )

    # 2. Remove the composite unique constraints.
    op.drop_constraint(
        "uq_users_clinic_id_id",
        "users",
        type_="unique",
    )

    op.drop_constraint(
        "uq_doctors_clinic_id_id",
        "doctors",
        type_="unique",
    )

    # 3. Restore the original independent foreign keys.
    op.create_foreign_key(
        op.f("appointments_patient_id_fkey"),
        "appointments",
        "users",
        ["patient_id"],
        ["id"],
    )

    op.create_foreign_key(
        op.f("appointments_doctor_id_fkey"),
        "appointments",
        "doctors",
        ["doctor_id"],
        ["id"],
    )
