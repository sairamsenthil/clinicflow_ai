
"""add appointment overlap constraint

Revision ID: 29fb3a0be736
Revises: 0cc360275fdd
"""

from typing import Sequence, Union

from alembic import op


revision: str = "29fb3a0be736"
down_revision: Union[str, Sequence[str], None] = "0cc360275fdd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Ensure PostgreSQL has the required GiST operator support.
    op.execute(
        "CREATE EXTENSION IF NOT EXISTS btree_gist"
    )

    # Prevent overlapping pending or confirmed appointments
    # for the same dentist.
    op.execute("""
        ALTER TABLE appointments
        ADD CONSTRAINT ex_appointments_no_doctor_overlap
        EXCLUDE USING gist (
            doctor_id WITH =,
            tstzrange(start_at, end_at, '[)') WITH &&
        )
        WHERE (status IN ('pending', 'confirmed'))
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE appointments
        DROP CONSTRAINT IF EXISTS ex_appointments_no_doctor_overlap
    """)
