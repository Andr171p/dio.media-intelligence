"""Таблицы ревизии спикеров, участников, упоминаний, дорожек и привязок."""

from typing import Any

from uuid import UUID

from ddf.infra.database.sqlalchemy import Base, EntityMixin
from ddf.infra.database.sqlalchemy.types import Str255
from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from .mixins import VersionedMixin


class SpeakerRevisionOrm(Base, EntityMixin, VersionedMixin):
    """Снимок состава участников и привязок авторства."""

    __tablename__ = "speaker_revisions"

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
    number: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint("recording_id", "number", name="uq_speaker_revisions_recording_number"),)


class ParticipantOrm(Base, EntityMixin):
    """Человек, найденный в записи или добавленный пользователем."""

    __tablename__ = "participants"

    recording_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
    )
    speaker_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("speaker_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    display_name: Mapped[Str255]
    origin: Mapped[str] = mapped_column(String(32), nullable=False)

    __table_args__ = (Index("ix_participants_speaker_revision_id", "speaker_revision_id"),)


class ParticipantMentionOrm(Base, EntityMixin):
    """Упоминание человека в речи, на кадре или в метаданных."""

    __tablename__ = "participant_mentions"

    recording_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
    )
    speaker_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("speaker_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    participant_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("participants.id", ondelete="SET NULL"),
        nullable=True,
    )
    timeline_item_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("timeline_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))

    __table_args__ = (Index("ix_participant_mentions_speaker_revision_id", "speaker_revision_id"),)


class SpeakerClusterOrm(Base, EntityMixin):
    """Техническая дорожка речи внутри ревизии спикеров."""

    __tablename__ = "speaker_clusters"

    recording_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
    )
    speaker_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("speaker_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    timeline_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("timeline_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    speaker_key: Mapped[str] = mapped_column(String(128), nullable=False)

    __table_args__ = (Index("ix_speaker_clusters_speaker_revision_id", "speaker_revision_id"),)


class SpeakerBindingOrm(Base, EntityMixin):
    """Связь дорожки или фрагмента речи с участником."""

    __tablename__ = "speaker_bindings"

    recording_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
    )
    speaker_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("speaker_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    participant_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("participants.id", ondelete="SET NULL"),
        nullable=True,
    )
    speaker_cluster_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("speaker_clusters.id", ondelete="SET NULL"),
        nullable=True,
    )
    timeline_item_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("timeline_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=sql_text("false"))
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))

    __table_args__ = (Index("ix_speaker_bindings_speaker_revision_id", "speaker_revision_id"),)
