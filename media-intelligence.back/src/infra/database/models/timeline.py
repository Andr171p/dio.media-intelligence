from typing import Any

from uuid import UUID

from ddf.infra.database.sqlalchemy import Base, EntityMixin
from ddf.infra.database.sqlalchemy.types import TextNull, UuidNull
from sqlalchemy import BigInteger, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from .mixins import VersionedMixin


class TimelineRevisionOrm(EntityMixin, VersionedMixin, Base):
    __tablename__ = "timeline_revisions"

    recording_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    previous_revision_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("timeline_revisions.id", ondelete="SET NULL"),
        nullable=True,
    )

    __table_args__ = (Index("ix_timeline_revisions_recording", "recording_id", "created_at"),)


class TimelineRevisionSourceOrm(EntityMixin, Base):
    __tablename__ = "timeline_revision_sources"

    timeline_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("timeline_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recording_sources.id", ondelete="CASCADE"),
        nullable=False,
    )

    position: Mapped[int] = mapped_column(nullable=False)
    offset_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    processing_job_id: Mapped[UuidNull]
    transcript_asset_id: Mapped[UuidNull]
    timeline_asset_id: Mapped[UuidNull]

    speaker_overlaps: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)

    __table_args__ = (
        UniqueConstraint("timeline_revision_id", "source_id", name="uq_timeline_revision_sources_rev_source"),
        UniqueConstraint("timeline_revision_id", "position", name="uq_timeline_revision_sources_rev_pos"),
    )


class TimelineItemOrm(EntityMixin, Base):
    __tablename__ = "timeline_items"

    timeline_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("timeline_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    recording_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recording_sources.id", ondelete="CASCADE"),
        nullable=False,
    )

    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    start_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    end_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    import_key: Mapped[str] = mapped_column(String(255), nullable=False)
    speaker_key: Mapped[str | None] = mapped_column(String(128), nullable=True)

    text: Mapped[TextNull]
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    __table_args__ = (
        UniqueConstraint("timeline_revision_id", "import_key", name="uq_timeline_items_rev_import_key"),
        Index("ix_timeline_items_rev_time", "timeline_revision_id", "start_ms", "id"),
        Index("ix_timeline_items_rev_kind_time", "timeline_revision_id", "kind", "start_ms"),
        Index("ix_timeline_items_rev_speaker", "timeline_revision_id", "speaker_key"),
    )


class TimelineChapterOrm(EntityMixin, Base):
    __tablename__ = "timeline_chapters"

    timeline_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("timeline_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    recording_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    position: Mapped[int] = mapped_column(nullable=False)
    start_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    end_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[TextNull]
    preview_item_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("timeline_items.id", ondelete="SET NULL"),
        nullable=True,
    )

    __table_args__ = (
        UniqueConstraint("timeline_revision_id", "position", name="uq_timeline_chapters_rev_position"),
        Index("ix_timeline_chapters_rev_start", "timeline_revision_id", "start_ms"),
    )
