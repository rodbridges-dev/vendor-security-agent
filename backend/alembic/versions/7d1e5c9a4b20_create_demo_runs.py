"""create demo runs, to count live runs from the public page

Revision ID: 7d1e5c9a4b20
Revises: ba4933873a87
"""

from alembic import op

revision = "7d1e5c9a4b20"
down_revision = "ba4933873a87"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE demo_runs (
            visitor text NOT NULL,
            started_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        DO $$
        DECLARE
            role_name text;
        BEGIN
            -- The app's database user: the first name is live, the second is local.
            FOR role_name IN
                SELECT rolname FROM pg_roles
                WHERE rolname IN ('showcase_runtime', 'investigation_runtime')
            LOOP
                EXECUTE format(
                    'GRANT SELECT, INSERT ON TABLE public.demo_runs TO %I', role_name
                );
            END LOOP;
        END
        $$;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE demo_runs")
