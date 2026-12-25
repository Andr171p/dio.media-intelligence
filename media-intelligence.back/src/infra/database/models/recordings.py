"""Таблицы логической записи и её источников."""

from typing import Any

from uuid import UUID

from ddf.infra.database.sqlalchemy import Base, EntityMixin
from ddf.infra.database.sqlalchemy.types import DatetimeTzNull, Str255, TextNull
from sqlalchemy import ForeignKey, Index, Integer, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from .mixins import VersionedMixin


class RecordingOrm(Base, EntityMixin, VersionedMixin):
    __tablename__ = "recordings"

    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    title: Mapped[Str255]
    description: Mapped[TextNull]
    recorded_on: Mapped[DatetimeTzNull]
    language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    current_timeline_revision_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    transcript_revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    current_speaker_revision_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    preparation: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    limitations: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    __table_args__ = (Index("ix_recordings_org_created_by", "organization_id", "created_by", "created_at"),)


class RecordingSourceOrm(Base, EntityMixin):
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
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    offset_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    __table_args__ = (
        UniqueConstraint("recording_id", "asset_id", name="uq_recording_sources_recording_asset"),
        UniqueConstraint("recording_id", "position", name="uq_recording_sources_recording_position"),
        Index("ix_recording_sources_asset_id", "asset_id"),
    )
