"""Add explicit conversation selection for the personal knowledge base."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4f8a2d91e70"
down_revision: Union[str, Sequence[str], None] = "8a71c2e4f903"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "conversation_sessions",
        sa.Column(
            "include_in_knowledge_base",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("conversation_sessions", "include_in_knowledge_base")
