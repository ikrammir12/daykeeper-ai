"""Add persistent research jobs, source records, and claim evidence."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f25a8d2c91b7"
down_revision: Union[str, Sequence[str], None] = "c4f8a2d91e70"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "research_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("conversation_id", sa.Integer(), nullable=True),
        sa.Column("query", sa.String(length=2000), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("research_plan", sa.JSON(), nullable=True),
        sa.Column("findings", sa.JSON(), nullable=True),
        sa.Column("methodology", sa.Text(), nullable=True),
        sa.Column("report_markdown", sa.Text(), nullable=True),
        sa.Column("approval_required", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("saved_note_id", sa.Integer(), nullable=True),
        sa.Column("indexed_in_knowledge_base", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("index_error", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversation_sessions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["saved_note_id"], ["notes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_research_jobs_owner_id", "research_jobs", ["owner_id"])
    op.create_index("ix_research_jobs_conversation_id", "research_jobs", ["conversation_id"])
    op.create_index("ix_research_jobs_status", "research_jobs", ["status"])

    op.create_table(
        "research_sources",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("citation_label", sa.String(length=10), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=1000), nullable=False),
        sa.Column("authors", sa.JSON(), nullable=False),
        sa.Column("publication_date", sa.String(length=80), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("publisher", sa.String(length=500), nullable=True),
        sa.Column("publication_name", sa.String(length=500), nullable=True),
        sa.Column("publication_type", sa.String(length=100), nullable=True),
        sa.Column("peer_reviewed", sa.Boolean(), nullable=True),
        sa.Column("passage", sa.Text(), nullable=False),
        sa.Column("source_metadata", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["research_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", "citation_label", name="uq_research_sources_job_label"),
    )
    op.create_index("ix_research_sources_job_id", "research_sources", ["job_id"])

    op.create_table(
        "research_evidence",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("claim", sa.Text(), nullable=False),
        sa.Column("relation", sa.String(length=30), nullable=False),
        sa.Column("passage", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["research_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["research_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_research_evidence_job_id", "research_evidence", ["job_id"])
    op.create_index("ix_research_evidence_source_id", "research_evidence", ["source_id"])


def downgrade() -> None:
    op.drop_index("ix_research_evidence_source_id", table_name="research_evidence")
    op.drop_index("ix_research_evidence_job_id", table_name="research_evidence")
    op.drop_table("research_evidence")
    op.drop_index("ix_research_sources_job_id", table_name="research_sources")
    op.drop_table("research_sources")
    op.drop_index("ix_research_jobs_status", table_name="research_jobs")
    op.drop_index("ix_research_jobs_conversation_id", table_name="research_jobs")
    op.drop_index("ix_research_jobs_owner_id", table_name="research_jobs")
    op.drop_table("research_jobs")
