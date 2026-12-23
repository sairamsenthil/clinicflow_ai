
"""add patient appointment overlap constraint

Revision ID: 868b37e6f8b4
Revises: 9606032d2fbd
Create Date: 2026-12-20 19:13:23.997176

"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "868b37e6f8b4"
down_revision: Union[str, Sequence[str], None] = "9606032d2fbd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE appointments
        ADD CONSTRAINT ex_appointments_no_patient_overlap
        EXCLUDE USING gist (
            clinic_id WITH =,
            patient_id WITH =,
            tstzrange(start_at, end_at, '[)') WITH &&
        )
        WHERE (status IN ('pending', 'confirmed'));
        """
    )


def downgrade() -> None:
    op.drop_constraint(
        "ex_appointments_no_patient_overlap",
        "appointments",
        type_="exclude",
    )
