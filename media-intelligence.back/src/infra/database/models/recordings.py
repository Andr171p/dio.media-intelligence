from typing import Any

from uuid import UUID

from ddf.infra.database.sqlalchemy import Base, EntityMixin
from ddf.infra.database.sqlalchemy.types import DatetimeTzNull, StrNull, TextNull, UuidNull
from sqlalchemy import BigInteger, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .mixins import VersionedMixin


class RecordingSourceOrm(EntityMixin, Base):
    __tablename__ = "recording_sources"

    recording_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    asset_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    origin: Mapped[str] = mapped_column(String(32), nullable=False)
    capture: Mapped[str] = mapped_column(String(32), nullable=False)

    position: Mapped[int] = mapped_column(nullable=False)
    offset_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    duration_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    __table_args__ = (
        UniqueConstraint("recording_id", "asset_id", name="uq_recording_sources_recording_asset"),
        UniqueConstraint("recording_id", "position", name="uq_recording_sources_recording_position"),
        Index("ix_recording_sources_asset_id", "asset_id"),
    )


class RecordingPreparationOrm(EntityMixin, VersionedMixin, Base):
    __tablename__ = "recording_preparations"

    recording_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    effort: Mapped[str] = mapped_column(String(32), nullable=False)

    status: Mapped[str] = mapped_column(String(32), nullable=False)
    stage: Mapped[str] = mapped_column(String(64), nullable=False)

    timeline_revision_id: Mapped[UuidNull]
    original_subtitle_track_id: Mapped[UuidNull]
    speaker_revision_id: Mapped[UuidNull]

    media_jobs: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    limitations: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    started_at: Mapped[DatetimeTzNull]
    finished_at: Mapped[DatetimeTzNull]
    failure_code: Mapped[StrNull]

    __table_args__ = (
        Index("ix_recording_preparations_recording", "recording_id", "created_at"),
        Index("ix_recording_preparations_status", "status"),
        Index("ix_recording_preparations_media_jobs", "media_jobs", postgresql_using="gin"),
    )


class RecordingOrm(EntityMixin, VersionedMixin, Base):
    __tablename__ = "recordings"

    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    context: Mapped[TextNull]
    language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    recorded_on: Mapped[DatetimeTzNull]
    effort: Mapped[str] = mapped_column(String(32), nullable=False)

    status: Mapped[str] = mapped_column(String(32), nullable=False)

    active_preparation_id: Mapped[UuidNull]
    current_timeline_revision_id: Mapped[UuidNull]
    current_speaker_revision_id: Mapped[UuidNull]

    limitations: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    sources: Mapped[list[RecordingSourceOrm]] = relationship(
        cascade="all, delete-orphan",
        order_by="RecordingSourceOrm.position",
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_recordings_org_created", "organization_id", "created_at"),
        Index("ix_recordings_created_by", "created_by", "created_at"),
        Index("ix_recordings_org_status", "organization_id", "status"),
    )
