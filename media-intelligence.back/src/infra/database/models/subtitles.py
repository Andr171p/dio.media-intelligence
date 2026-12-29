from uuid import UUID

from ddf.infra.database.sqlalchemy import Base, EntityMixin
from ddf.infra.database.sqlalchemy.types import StrNull
from sqlalchemy import TEXT, BigInteger, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from .mixins import VersionedMixin


class SubtitleTrackOrm(EntityMixin, VersionedMixin, Base):
    __tablename__ = "subtitle_tracks"

    recording_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    timeline_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("timeline_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )

    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    source_track_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("subtitle_tracks.id", ondelete="SET NULL"),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(String(32), nullable=False)
    cues_count: Mapped[int] = mapped_column(nullable=False, default=0)
    failure_code: Mapped[StrNull]

    __table_args__ = (
        UniqueConstraint("timeline_revision_id", "kind", "language", name="uq_subtitle_tracks_rev_kind_lang"),
        Index("ix_subtitle_tracks_recording", "recording_id", "created_at"),
    )


class SubtitleCueOrm(EntityMixin, Base):
    __tablename__ = "subtitle_cues"

    track_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("subtitle_tracks.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recording_sources.id", ondelete="CASCADE"),
        nullable=False,
    )

    cue_index: Mapped[int] = mapped_column(nullable=False)
    start_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    end_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)

    speaker_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    text: Mapped[str] = mapped_column(TEXT, nullable=False)

    __table_args__ = (
        UniqueConstraint("track_id", "cue_index", name="uq_subtitle_cues_track_index"),
        Index("ix_subtitle_cues_track_start", "track_id", "start_ms"),
    )
