"""Durable bot reply payload and shared MAX request admission gate."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003_worker"
down_revision = "0002_domain"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "notification_outbox",
        sa.Column(
            "payload", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
    )
    op.create_check_constraint(
        op.f("ck_notification_outbox_payload_object"),
        "notification_outbox",
        "jsonb_typeof(payload) = 'object'",
    )
    op.create_table(
        "max_delivery_budget",
        sa.Column("id", sa.Integer(), nullable=False, autoincrement=False),
        sa.Column("next_send_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_max_delivery_budget"),
        sa.CheckConstraint("id = 1", name=op.f("ck_max_delivery_budget_singleton")),
    )


def downgrade():
    op.drop_table("max_delivery_budget")
    op.drop_constraint(
        op.f("ck_notification_outbox_payload_object"), "notification_outbox", type_="check"
    )
    op.drop_column("notification_outbox", "payload")
