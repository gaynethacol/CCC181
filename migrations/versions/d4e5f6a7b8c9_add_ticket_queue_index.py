"""Add composite index for ticket queue lookups.

Revision ID: d4e5f6a7b8c9
Revises: cc53d09f56a9
Create Date: 2026-12-01
"""

from alembic import op


revision = "d4e5f6a7b8c9"
down_revision = "cc53d09f56a9"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_tickets_service_status_queue
        ON tickets (service_id, status, queued_at, id);
        """
    )


def downgrade():
    op.execute(
        """
        DROP INDEX IF EXISTS ix_tickets_service_status_queue;
        """
    )
