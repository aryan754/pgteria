"""Initial PGteria 27-table normalized schema with partial unique indexes and RLS

Revision ID: 0001_initial_pgteria
Revises: None
Create Date: 2026-11-13
"""
from alembic import op
from app.models.entities import Base

revision = "0001_initial_pgteria"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp";')

    Base.metadata.create_all(bind=bind)

    if bind.dialect.name == "postgresql":
        op.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS uq_tenancies_one_active_per_tenant
            ON tenancies (tenant_id) WHERE status = 'ACTIVE';
            """
        )
        # Enable Row-Level Security on core tenant-isolated tables
        for table_name in ("properties", "tenants", "tenancies", "payments", "rent_obligations"):
            op.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY;")
            op.execute(
                f"""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM pg_policies WHERE tablename = '{table_name}' AND policyname = 'org_isolation_{table_name}'
                    ) THEN
                        CREATE POLICY org_isolation_{table_name} ON {table_name}
                        USING (
                            current_setting('app.current_org_id', true) IS NULL
                            OR current_setting('app.current_org_id', true) = ''
                            OR organization_id = current_setting('app.current_org_id', true)::uuid
                        );
                    END IF;
                END
                $$;
                """
            )


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
