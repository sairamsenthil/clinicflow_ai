"""enforce doctor specialisation clinic isolation

Revision ID: 65d2c5aa80b8
Revises: 29fb3a0be736
Create Date: 2026-12-19 18:02:37.302554

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "65d2c5aa80b8"
down_revision: Union[str, Sequence[str], None] = "29fb3a0be736"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Remove the old single-column relationship.
    op.drop_constraint(
        op.f("doctors_specialisation_id_fkey"),
        "doctors",
        type_="foreignkey",
    )

    # PostgreSQL requires the referenced column pair to be unique
    # before the composite foreign key can reference it.
    op.create_unique_constraint(
        "uq_specialisations_clinic_id_id",
        "specialisations",
        ["clinic_id", "id"],
    )

    # Ensure a doctor and its specialisation belong to the same clinic.
    op.create_foreign_key(
        "fk_doctors_clinic_specialisation",
        "doctors",
        "specialisations",
        ["clinic_id", "specialisation_id"],
        ["clinic_id", "id"],
    )


def downgrade() -> None:
    # Remove the composite relationship before removing its unique target.
    op.drop_constraint(
        "fk_doctors_clinic_specialisation",
        "doctors",
        type_="foreignkey",
    )

    op.drop_constraint(
        "uq_specialisations_clinic_id_id",
        "specialisations",
        type_="unique",
    )

    # Restore the original single-column relationship.
    op.create_foreign_key(
        op.f("doctors_specialisation_id_fkey"),
        "doctors",
        "specialisations",
        ["specialisation_id"],
        ["id"],
    )
