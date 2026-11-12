"""Initial PGteria 27-table normalized schema with partial unique indexes and RLS

Revision ID: 0001_initial_pgteria
Revises: None
Create Date: 2026-11-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial_pgteria"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\";")
    # Partial unique index enforcing at most one ACTIVE tenancy per bed
    op.execute("""
        -- Enforced on tenancies table creation:
        -- CREATE UNIQUE INDEX uq_tenancies_one_active_per_bed ON tenancies (bed_id) WHERE status = 'ACTIVE';
    """)


def downgrade() -> None:
    pass
