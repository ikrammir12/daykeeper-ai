"""Add durable approval requests, audit events, in-app notifications and preferences."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d19a6b8c4f21"
down_revision: Union[str, Sequence[str], None] = "f25a8d2c91b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "approval_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("conversation_id", sa.Integer(), nullable=True),
        sa.Column("thread_id", sa.String(length=255), nullable=True),
        sa.Column("action_type", sa.String(length=60), nullable=False),
        sa.Column("resource_type", sa.String(length=60), nullable=False),
        sa.Column("resource_id", sa.String(length=100), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("edited_payload", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="pending"),
        sa.Column("decision", sa.String(length=30), nullable=True),
        sa.Column("decision_note", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversation_sessions.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_approval_requests_owner_id", "approval_requests", ["owner_id"])
    op.create_index("ix_approval_requests_conversation_id", "approval_requests", ["conversation_id"])
    op.create_index("ix_approval_requests_thread_id", "approval_requests", ["thread_id"])
    op.create_index("ix_approval_requests_action_type", "approval_requests", ["action_type"])
    op.create_index("ix_approval_requests_status", "approval_requests", ["status"])

    op.create_table(
        "approval_audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("approval_request_id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("event", sa.String(length=40), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["approval_request_id"], ["approval_requests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_approval_audit_logs_approval_request_id", "approval_audit_logs", ["approval_request_id"])
    op.create_index("ix_approval_audit_logs_owner_id", "approval_audit_logs", ["owner_id"])

    op.create_table(
        "in_app_notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("related_type", sa.String(length=60), nullable=True),
        sa.Column("related_id", sa.String(length=100), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_in_app_notifications_owner_id", "in_app_notifications", ["owner_id"])
    op.create_index("ix_in_app_notifications_category", "in_app_notifications", ["category"])
    op.create_index("ix_in_app_notifications_is_read", "in_app_notifications", ["is_read"])

    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("notifications_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("in_app_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("reminders_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("research_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("approvals_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("owner_id", name="uq_notification_preferences_owner_id"),
    )
    op.create_index("ix_notification_preferences_owner_id", "notification_preferences", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_notification_preferences_owner_id", table_name="notification_preferences")
    op.drop_table("notification_preferences")
    op.drop_index("ix_in_app_notifications_is_read", table_name="in_app_notifications")
    op.drop_index("ix_in_app_notifications_category", table_name="in_app_notifications")
    op.drop_index("ix_in_app_notifications_owner_id", table_name="in_app_notifications")
    op.drop_table("in_app_notifications")
    op.drop_index("ix_approval_audit_logs_owner_id", table_name="approval_audit_logs")
    op.drop_index("ix_approval_audit_logs_approval_request_id", table_name="approval_audit_logs")
    op.drop_table("approval_audit_logs")
    op.drop_index("ix_approval_requests_status", table_name="approval_requests")
    op.drop_index("ix_approval_requests_action_type", table_name="approval_requests")
    op.drop_index("ix_approval_requests_thread_id", table_name="approval_requests")
    op.drop_index("ix_approval_requests_conversation_id", table_name="approval_requests")
    op.drop_index("ix_approval_requests_owner_id", table_name="approval_requests")
    op.drop_table("approval_requests")
