"""Fields required by the redesigned workspace UI.

Revision ID: a1f7c3d9e250
Revises: d19a6b8c4f21
"""
from alembic import op
import sqlalchemy as sa

revision = "a1f7c3d9e250"
down_revision = "d19a6b8c4f21"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("progress", sa.Integer(), nullable=False, server_default="0"))
    op.execute("UPDATE tasks SET progress = 100 WHERE status = 'completed'")
    op.add_column("reminders", sa.Column("category", sa.String(20), nullable=False, server_default="other"))
    op.add_column("documents", sa.Column("page_count", sa.Integer(), nullable=True))
    op.add_column("documents", sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("research_jobs", sa.Column("stage", sa.String(20), nullable=True))
    op.create_table(
        "user_preferences",
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("data", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("user_preferences")
    op.drop_column("research_jobs", "stage")
    op.drop_column("documents", "indexed_at")
    op.drop_column("documents", "page_count")
    op.drop_column("reminders", "category")
    op.drop_column("tasks", "progress")
