"""Таблицы ревизии Timeline, снимка источников и элементов шкалы."""

from typing import Any

from uuid import UUID

from ddf.infra.database.sqlalchemy import Base, EntityMixin
from ddf.infra.database.sqlalchemy.types import TextNull
from sqlalchemy import ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from .mixins import VersionedMixin


class TimelineRevisionOrm(Base, EntityMixin, VersionedMixin):
    """Снимок нормализованного содержимого записи."""

    __tablename__ = "timeline_revisions"

    recording_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    previous_revision_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

    __table_args__ = (Index("ix_timeline_revisions_recording_created_at", "recording_id", "created_at"),)


class TimelineRevisionSourceOrm(Base, EntityMixin):
    """Источник, зафиксированный в конкретной ревизии Timeline."""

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
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    offset_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=sql_text("0"))
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    processing_job_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    transcript_asset_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    timeline_asset_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "timeline_revision_id",
            "source_id",
            name="uq_timeline_revision_sources_revision_source",
        ),
    )


class TimelineItemOrm(Base, EntityMixin):
    """Элемент временной шкалы внутри ревизии Timeline."""

    __tablename__ = "timeline_items"

    timeline_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("timeline_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    recording_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recording_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    start_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    end_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    speaker_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    text: Mapped[TextNull]
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))
    import_key: Mapped[str] = mapped_column(String(512), nullable=False)

    __table_args__ = (
        UniqueConstraint("timeline_revision_id", "import_key", name="uq_timeline_items_revision_import_key"),
        Index("ix_timeline_items_revision_start_ms", "timeline_revision_id", "start_ms"),
        Index("ix_timeline_items_revision_kind_start_ms", "timeline_revision_id", "kind", "start_ms"),
    )
