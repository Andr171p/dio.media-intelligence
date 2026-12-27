"""create_timeline_and_speakers

Revision ID: a1c0ffee0002
Revises: a1c0ffee0001
Create Date: 2026-12-25 20:00:00.000000

"""

from typing import Union
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a1c0ffee0002"
down_revision: str | Sequence[str] | None = "a1c0ffee0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "timeline_revisions",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("previous_revision_id", sa.UUID(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_timeline_revisions_recording_created_at",
        "timeline_revisions",
        ["recording_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "timeline_revision_sources",
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("offset_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("processing_job_id", sa.UUID(), nullable=True),
        sa.Column("transcript_asset_id", sa.UUID(), nullable=True),
        sa.Column("timeline_asset_id", sa.UUID(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["timeline_revision_id"], ["timeline_revisions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["recording_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "timeline_revision_id",
            "source_id",
            name="uq_timeline_revision_sources_revision_source",
        ),
    )

    op.create_table(
        "timeline_items",
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("start_ms", sa.Integer(), nullable=False),
        sa.Column("end_ms", sa.Integer(), nullable=True),
        sa.Column("speaker_key", sa.String(length=128), nullable=True),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column(
            "payload", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column("import_key", sa.String(length=512), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["timeline_revision_id"], ["timeline_revisions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["recording_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("timeline_revision_id", "import_key", name="uq_timeline_items_revision_import_key"),
    )
    op.create_index(
        "ix_timeline_items_revision_start_ms",
        "timeline_items",
        ["timeline_revision_id", "start_ms"],
        unique=False,
    )
    op.create_index(
        "ix_timeline_items_revision_kind_start_ms",
        "timeline_items",
        ["timeline_revision_id", "kind", "start_ms"],
        unique=False,
    )

    op.create_table(
        "speaker_revisions",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["timeline_revision_id"], ["timeline_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("recording_id", "number", name="uq_speaker_revisions_recording_number"),
    )

    op.create_table(
        "participants",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("speaker_revision_id", sa.UUID(), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("origin", sa.String(length=32), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["speaker_revision_id"], ["speaker_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_participants_speaker_revision_id", "participants", ["speaker_revision_id"], unique=False)

    op.create_table(
        "speaker_clusters",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("speaker_revision_id", sa.UUID(), nullable=False),
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("speaker_key", sa.String(length=128), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["speaker_revision_id"], ["speaker_revisions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["timeline_revision_id"], ["timeline_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_speaker_clusters_speaker_revision_id",
        "speaker_clusters",
        ["speaker_revision_id"],
        unique=False,
    )

    op.create_table(
        "participant_mentions",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("speaker_revision_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("participant_id", sa.UUID(), nullable=True),
        sa.Column("timeline_item_id", sa.UUID(), nullable=True),
        sa.Column(
            "payload", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["speaker_revision_id"], ["speaker_revisions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["participant_id"], ["participants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["timeline_item_id"], ["timeline_items.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_participant_mentions_speaker_revision_id",
        "participant_mentions",
        ["speaker_revision_id"],
        unique=False,
    )

    op.create_table(
        "speaker_bindings",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("speaker_revision_id", sa.UUID(), nullable=False),
        sa.Column("participant_id", sa.UUID(), nullable=True),
        sa.Column("speaker_cluster_id", sa.UUID(), nullable=True),
        sa.Column("timeline_item_id", sa.UUID(), nullable=True),
        sa.Column("confidence", sa.String(length=16), nullable=False),
        sa.Column("accepted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "evidence", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["speaker_revision_id"], ["speaker_revisions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["participant_id"], ["participants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["speaker_cluster_id"], ["speaker_clusters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["timeline_item_id"], ["timeline_items.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_speaker_bindings_speaker_revision_id",
        "speaker_bindings",
        ["speaker_revision_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_speaker_bindings_speaker_revision_id", table_name="speaker_bindings")
    op.drop_table("speaker_bindings")
    op.drop_index("ix_participant_mentions_speaker_revision_id", table_name="participant_mentions")
    op.drop_table("participant_mentions")
    op.drop_index("ix_speaker_clusters_speaker_revision_id", table_name="speaker_clusters")
    op.drop_table("speaker_clusters")
    op.drop_index("ix_participants_speaker_revision_id", table_name="participants")
    op.drop_table("participants")
    op.drop_table("speaker_revisions")
    op.drop_index("ix_timeline_items_revision_kind_start_ms", table_name="timeline_items")
    op.drop_index("ix_timeline_items_revision_start_ms", table_name="timeline_items")
    op.drop_table("timeline_items")
    op.drop_table("timeline_revision_sources")
    op.drop_index("ix_timeline_revisions_recording_created_at", table_name="timeline_revisions")
    op.drop_table("timeline_revisions")
