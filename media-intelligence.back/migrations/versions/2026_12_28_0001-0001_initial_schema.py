"""initial_schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-28 00:01:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # EntityMixin expects uuid_generate_v7(); PostgreSQL 18 provides native uuidv7().
    op.execute(
        """
        CREATE OR REPLACE FUNCTION uuid_generate_v7()
        RETURNS uuid
        LANGUAGE sql
        VOLATILE
        AS $$
            SELECT uuidv7();
        $$;
        """
    )

    op.create_table(
        "analysis_profiles",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("draft_config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("draft_status", sa.String(length=32), nullable=False),
        sa.Column("current_version_id", sa.UUID(), nullable=True),
        sa.Column("current_version_number", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "key", name="uq_analysis_profiles_org_key"),
    )
    op.create_table(
        "outbox_messages",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("type_", sa.String(length=255), nullable=False),
        sa.Column("occurred_on", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_outbox_messages_pending",
        "outbox_messages",
        ["available_at", "id"],
        unique=False,
        postgresql_where=sa.text("processed_at IS NULL AND failed_at IS NULL"),
    )
    op.create_table(
        "recordings",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("context", sa.TEXT(), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=True),
        sa.Column("recorded_on", sa.DateTime(timezone=True), nullable=True),
        sa.Column("effort", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("active_preparation_id", sa.UUID(), nullable=True),
        sa.Column("current_timeline_revision_id", sa.UUID(), nullable=True),
        sa.Column("current_speaker_revision_id", sa.UUID(), nullable=True),
        sa.Column("limitations", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_recordings_created_by", "recordings", ["created_by", "created_at"], unique=False)
    op.create_index("ix_recordings_org_created", "recordings", ["organization_id", "created_at"], unique=False)
    op.create_index("ix_recordings_org_status", "recordings", ["organization_id", "status"], unique=False)
    op.create_table(
        "stored_events",
        sa.Column("event_id", sa.UUID(), nullable=False),
        sa.Column("event_type", sa.String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("occurred_on", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("entity_id", sa.UUID(), nullable=True),
        sa.Column("entity_type", sa.String(), nullable=True),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("correlation_id", sa.UUID(), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("event_id"),
    )
    op.create_index(
        "ix_stored_events_correlation",
        "stored_events",
        ["correlation_id", "event_id"],
        unique=False,
        postgresql_where=sa.text("correlation_id IS NOT NULL"),
    )
    op.create_index("ix_stored_events_entity", "stored_events", ["entity_type", "entity_id", "event_id"], unique=False)
    op.create_index(
        "ix_stored_events_entity_id",
        "stored_events",
        ["entity_id", "event_id"],
        unique=False,
        postgresql_where=sa.text("entity_id IS NOT NULL"),
    )
    op.create_index("ix_stored_events_event_type", "stored_events", ["event_type", "event_id"], unique=False)
    op.create_index("ix_stored_events_recorded_at", "stored_events", ["recorded_at", "event_id"], unique=False)
    op.create_table(
        "analysis_profile_versions",
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("format_version", sa.String(length=64), nullable=False),
        sa.Column("compiler_version", sa.String(length=64), nullable=False),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("compiled", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["profile_id"], ["analysis_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("profile_id", "version_number", name="uq_analysis_profile_versions_profile_num"),
    )
    op.create_table(
        "recording_preparations",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("effort", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("stage", sa.String(length=64), nullable=False),
        sa.Column("timeline_revision_id", sa.UUID(), nullable=True),
        sa.Column("original_subtitle_track_id", sa.UUID(), nullable=True),
        sa.Column("speaker_revision_id", sa.UUID(), nullable=True),
        sa.Column("media_jobs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("limitations", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_code", sa.String(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_recording_preparations_media_jobs",
        "recording_preparations",
        ["media_jobs"],
        unique=False,
        postgresql_using="gin",
    )
    op.create_index(
        "ix_recording_preparations_recording",
        "recording_preparations",
        ["recording_id", "created_at"],
        unique=False,
    )
    op.create_index("ix_recording_preparations_status", "recording_preparations", ["status"], unique=False)
    op.create_table(
        "recording_sources",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("asset_id", sa.UUID(), nullable=False),
        sa.Column("origin", sa.String(length=32), nullable=False),
        sa.Column("capture", sa.String(length=32), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("offset_ms", sa.BigInteger(), nullable=False),
        sa.Column("duration_ms", sa.BigInteger(), nullable=True),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("recording_id", "asset_id", name="uq_recording_sources_recording_asset"),
        sa.UniqueConstraint("recording_id", "position", name="uq_recording_sources_recording_position"),
    )
    op.create_index("ix_recording_sources_asset_id", "recording_sources", ["asset_id"], unique=False)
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
        sa.ForeignKeyConstraint(["previous_revision_id"], ["timeline_revisions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_timeline_revisions_recording", "timeline_revisions", ["recording_id", "created_at"], unique=False)
    op.create_table(
        "analysis_runs",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("requested_by", sa.UUID(), nullable=False),
        sa.Column("profile_version_id", sa.UUID(), nullable=False),
        sa.Column("requested_recording_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("effort", sa.String(length=32), nullable=False),
        sa.Column("inputs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("user_context", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("model_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("policy_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("checkpoint", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("cache_key", sa.String(length=255), nullable=True),
        sa.Column("limitation", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancellation_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_code", sa.String(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.ForeignKeyConstraint(["profile_version_id"], ["analysis_profile_versions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_analysis_runs_cache_key",
        "analysis_runs",
        ["organization_id", "cache_key"],
        unique=False,
        postgresql_where=sa.text("cache_key IS NOT NULL"),
    )
    op.create_index("ix_analysis_runs_org_created", "analysis_runs", ["organization_id", "created_at"], unique=False)
    op.create_index("ix_analysis_runs_requested_by", "analysis_runs", ["requested_by", "created_at"], unique=False)
    op.create_index(
        "ix_analysis_runs_requested_recordings",
        "analysis_runs",
        ["requested_recording_ids"],
        unique=False,
        postgresql_using="gin",
    )
    op.create_table(
        "evidences",
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("content_hash", sa.String(length=128), nullable=False),
        sa.Column("start_ms", sa.BigInteger(), nullable=False),
        sa.Column("end_ms", sa.BigInteger(), nullable=True),
        sa.Column("reference", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["recording_sources.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["timeline_revision_id"], ["timeline_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("timeline_revision_id", "content_hash", name="uq_evidences_rev_content_hash"),
    )
    op.create_index("ix_evidences_recording", "evidences", ["recording_id", "start_ms"], unique=False)
    op.create_table(
        "speaker_revisions",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("talk_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("resolution_meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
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
    op.create_index("ix_speaker_revisions_timeline", "speaker_revisions", ["timeline_revision_id"], unique=False)
    op.create_table(
        "subtitle_tracks",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("source_track_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("cues_count", sa.Integer(), nullable=False),
        sa.Column("failure_code", sa.String(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.ForeignKeyConstraint(["recording_id"], ["recordings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_track_id"], ["subtitle_tracks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["timeline_revision_id"], ["timeline_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("timeline_revision_id", "kind", "language", name="uq_subtitle_tracks_rev_kind_lang"),
    )
    op.create_index("ix_subtitle_tracks_recording", "subtitle_tracks", ["recording_id", "created_at"], unique=False)
    op.create_table(
        "timeline_items",
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("start_ms", sa.BigInteger(), nullable=False),
        sa.Column("end_ms", sa.BigInteger(), nullable=True),
        sa.Column("import_key", sa.String(length=255), nullable=False),
        sa.Column("speaker_key", sa.String(length=128), nullable=True),
        sa.Column("text", sa.TEXT(), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["source_id"], ["recording_sources.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["timeline_revision_id"], ["timeline_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("timeline_revision_id", "import_key", name="uq_timeline_items_rev_import_key"),
    )
    op.create_index(
        "ix_timeline_items_rev_kind_time",
        "timeline_items",
        ["timeline_revision_id", "kind", "start_ms"],
        unique=False,
    )
    op.create_index("ix_timeline_items_rev_speaker", "timeline_items", ["timeline_revision_id", "speaker_key"], unique=False)
    op.create_index("ix_timeline_items_rev_time", "timeline_items", ["timeline_revision_id", "start_ms", "id"], unique=False)
    op.create_table(
        "timeline_revision_sources",
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("offset_ms", sa.BigInteger(), nullable=False),
        sa.Column("duration_ms", sa.BigInteger(), nullable=True),
        sa.Column("processing_job_id", sa.UUID(), nullable=True),
        sa.Column("transcript_asset_id", sa.UUID(), nullable=True),
        sa.Column("timeline_asset_id", sa.UUID(), nullable=True),
        sa.Column("speaker_overlaps", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["source_id"], ["recording_sources.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["timeline_revision_id"], ["timeline_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("timeline_revision_id", "position", name="uq_timeline_revision_sources_rev_pos"),
        sa.UniqueConstraint("timeline_revision_id", "source_id", name="uq_timeline_revision_sources_rev_source"),
    )
    op.create_table(
        "findings",
        sa.Column("analysis_run_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("section_key", sa.String(length=128), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_provisional", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["analysis_run_id"], ["analysis_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_findings_run_section_pos", "findings", ["analysis_run_id", "section_key", "position"], unique=False)
    op.create_table(
        "participants",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("speaker_revision_id", sa.UUID(), nullable=False),
        sa.Column("presence", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("aliases", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("role_hint", sa.String(length=255), nullable=True),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("user_origin", sa.String(length=32), nullable=True),
        sa.Column("user_confidence", sa.String(length=32), nullable=True),
        sa.Column("confidence", sa.String(length=32), nullable=False),
        sa.Column("origin", sa.String(length=32), nullable=False),
        sa.Column("talk_stats", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["speaker_revision_id"], ["speaker_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_participants_revision", "participants", ["speaker_revision_id"], unique=False)
    op.create_index(
        "ix_participants_user_id",
        "participants",
        ["user_id"],
        unique=False,
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )
    op.create_table(
        "subtitle_cues",
        sa.Column("track_id", sa.UUID(), nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("cue_index", sa.Integer(), nullable=False),
        sa.Column("start_ms", sa.BigInteger(), nullable=False),
        sa.Column("end_ms", sa.BigInteger(), nullable=False),
        sa.Column("speaker_key", sa.String(length=128), nullable=True),
        sa.Column("text", sa.TEXT(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["source_id"], ["recording_sources.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["track_id"], ["subtitle_tracks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("track_id", "cue_index", name="uq_subtitle_cues_track_index"),
    )
    op.create_index("ix_subtitle_cues_track_start", "subtitle_cues", ["track_id", "start_ms"], unique=False)
    op.create_table(
        "timeline_chapters",
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("start_ms", sa.BigInteger(), nullable=False),
        sa.Column("end_ms", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("summary", sa.TEXT(), nullable=True),
        sa.Column("preview_item_id", sa.UUID(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["preview_item_id"], ["timeline_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["timeline_revision_id"], ["timeline_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("timeline_revision_id", "position", name="uq_timeline_chapters_rev_position"),
    )
    op.create_index("ix_timeline_chapters_rev_start", "timeline_chapters", ["timeline_revision_id", "start_ms"], unique=False)
    op.create_table(
        "finding_evidences",
        sa.Column("finding_id", sa.UUID(), nullable=False),
        sa.Column("evidence_id", sa.UUID(), nullable=False),
        sa.Column("relation", sa.String(length=32), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidences.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["finding_id"], ["findings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("finding_id", "evidence_id", "relation", name="uq_finding_evidences_pair"),
    )
    op.create_index("ix_finding_evidences_evidence", "finding_evidences", ["evidence_id"], unique=False)
    op.create_table(
        "participant_evidences",
        sa.Column("speaker_revision_id", sa.UUID(), nullable=False),
        sa.Column("participant_id", sa.UUID(), nullable=False),
        sa.Column("evidence_id", sa.UUID(), nullable=False),
        sa.Column("reason", sa.TEXT(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidences.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["participant_id"], ["participants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["speaker_revision_id"], ["speaker_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("participant_id", "evidence_id", name="uq_participant_evidences_pair"),
    )
    op.create_index("ix_participant_evidences_revision", "participant_evidences", ["speaker_revision_id"], unique=False)
    op.create_table(
        "speaker_clusters",
        sa.Column("recording_id", sa.UUID(), nullable=False),
        sa.Column("speaker_revision_id", sa.UUID(), nullable=False),
        sa.Column("timeline_revision_id", sa.UUID(), nullable=False),
        sa.Column("cluster_key", sa.String(length=128), nullable=False),
        sa.Column("display_label", sa.String(length=255), nullable=False),
        sa.Column("raw_speaker_keys", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("participant_id", sa.UUID(), nullable=True),
        sa.Column("binding_confidence", sa.String(length=32), nullable=False),
        sa.Column("accepted", sa.Boolean(), nullable=False),
        sa.Column("is_mixed", sa.Boolean(), nullable=False),
        sa.Column("talk_stats", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["participant_id"], ["participants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["speaker_revision_id"], ["speaker_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("speaker_revision_id", "cluster_key", name="uq_speaker_clusters_rev_key"),
    )
    op.create_table(
        "speaker_cluster_evidences",
        sa.Column("speaker_revision_id", sa.UUID(), nullable=False),
        sa.Column("speaker_cluster_id", sa.UUID(), nullable=False),
        sa.Column("evidence_id", sa.UUID(), nullable=False),
        sa.Column("reason", sa.TEXT(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuid_generate_v7()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidences.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["speaker_cluster_id"], ["speaker_clusters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["speaker_revision_id"], ["speaker_revisions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("speaker_cluster_id", "evidence_id", name="uq_speaker_cluster_evidences_pair"),
    )
    op.create_index(
        "ix_speaker_cluster_evidences_revision",
        "speaker_cluster_evidences",
        ["speaker_revision_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_speaker_cluster_evidences_revision", table_name="speaker_cluster_evidences")
    op.drop_table("speaker_cluster_evidences")
    op.drop_table("speaker_clusters")
    op.drop_index("ix_participant_evidences_revision", table_name="participant_evidences")
    op.drop_table("participant_evidences")
    op.drop_index("ix_finding_evidences_evidence", table_name="finding_evidences")
    op.drop_table("finding_evidences")
    op.drop_index("ix_timeline_chapters_rev_start", table_name="timeline_chapters")
    op.drop_table("timeline_chapters")
    op.drop_index("ix_subtitle_cues_track_start", table_name="subtitle_cues")
    op.drop_table("subtitle_cues")
    op.drop_index("ix_participants_user_id", table_name="participants", postgresql_where=sa.text("user_id IS NOT NULL"))
    op.drop_index("ix_participants_revision", table_name="participants")
    op.drop_table("participants")
    op.drop_index("ix_findings_run_section_pos", table_name="findings")
    op.drop_table("findings")
    op.drop_table("timeline_revision_sources")
    op.drop_index("ix_timeline_items_rev_time", table_name="timeline_items")
    op.drop_index("ix_timeline_items_rev_speaker", table_name="timeline_items")
    op.drop_index("ix_timeline_items_rev_kind_time", table_name="timeline_items")
    op.drop_table("timeline_items")
    op.drop_index("ix_subtitle_tracks_recording", table_name="subtitle_tracks")
    op.drop_table("subtitle_tracks")
    op.drop_index("ix_speaker_revisions_timeline", table_name="speaker_revisions")
    op.drop_table("speaker_revisions")
    op.drop_index("ix_evidences_recording", table_name="evidences")
    op.drop_table("evidences")
    op.drop_index("ix_analysis_runs_requested_recordings", table_name="analysis_runs", postgresql_using="gin")
    op.drop_index("ix_analysis_runs_requested_by", table_name="analysis_runs")
    op.drop_index("ix_analysis_runs_org_created", table_name="analysis_runs")
    op.drop_index(
        "ix_analysis_runs_cache_key",
        table_name="analysis_runs",
        postgresql_where=sa.text("cache_key IS NOT NULL"),
    )
    op.drop_table("analysis_runs")
    op.drop_index("ix_timeline_revisions_recording", table_name="timeline_revisions")
    op.drop_table("timeline_revisions")
    op.drop_index("ix_recording_sources_asset_id", table_name="recording_sources")
    op.drop_table("recording_sources")
    op.drop_index("ix_recording_preparations_status", table_name="recording_preparations")
    op.drop_index("ix_recording_preparations_recording", table_name="recording_preparations")
    op.drop_index("ix_recording_preparations_media_jobs", table_name="recording_preparations", postgresql_using="gin")
    op.drop_table("recording_preparations")
    op.drop_table("analysis_profile_versions")
    op.drop_index("ix_stored_events_recorded_at", table_name="stored_events")
    op.drop_index("ix_stored_events_event_type", table_name="stored_events")
    op.drop_index(
        "ix_stored_events_entity_id",
        table_name="stored_events",
        postgresql_where=sa.text("entity_id IS NOT NULL"),
    )
    op.drop_index("ix_stored_events_entity", table_name="stored_events")
    op.drop_index(
        "ix_stored_events_correlation",
        table_name="stored_events",
        postgresql_where=sa.text("correlation_id IS NOT NULL"),
    )
    op.drop_table("stored_events")
    op.drop_index("ix_recordings_org_status", table_name="recordings")
    op.drop_index("ix_recordings_org_created", table_name="recordings")
    op.drop_index("ix_recordings_created_by", table_name="recordings")
    op.drop_table("recordings")
    op.drop_index(
        "ix_outbox_messages_pending",
        table_name="outbox_messages",
        postgresql_where=sa.text("processed_at IS NULL AND failed_at IS NULL"),
    )
    op.drop_table("outbox_messages")
    op.drop_table("analysis_profiles")
    op.execute("DROP FUNCTION IF EXISTS uuid_generate_v7();")
