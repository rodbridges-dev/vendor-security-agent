"""grant runtime database permissions

Revision ID: ba4933873a87
Revises: 2c25b367a34f
"""

from alembic import op


revision = "ba4933873a87"
down_revision = "2c25b367a34f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM pg_roles
                WHERE rolname = 'showcase_runtime'
            ) THEN
                GRANT SELECT, INSERT
                ON TABLE public.vendors, public.documents, public.document_chunks
                TO showcase_runtime;

                GRANT SELECT
                ON TABLE public.investigations
                TO showcase_runtime;

                GRANT USAGE, SELECT
                ON SEQUENCE public.document_chunks_id_seq
                TO showcase_runtime;
            END IF;
        END
        $$;
    """)


def downgrade() -> None:
    op.execute("""
        REVOKE SELECT, INSERT
        ON TABLE public.vendors, public.documents, public.document_chunks
        FROM showcase_runtime
    """)

    op.execute("""
        REVOKE SELECT
        ON TABLE public.investigations
        FROM showcase_runtime
    """)

    op.execute("""
        REVOKE USAGE, SELECT
        ON SEQUENCE public.document_chunks_id_seq
        FROM showcase_runtime
    """)
