from typing import Any

from uuid import UUID

from ddf.infra.database.sqlalchemy import Base, EntityMixin
from ddf.infra.database.sqlalchemy.types import UuidNull
from sqlalchemy import TEXT, Boolean, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .mixins import VersionedMixin


class ParticipantOrm(EntityMixin, Base):
    __tablename__ = "participants"

    recording_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    speaker_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("speaker_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )

    presence: Mapped[str] = mapped_column(String(32), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    aliases: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    role_hint: Mapped[str | None] = mapped_column(String(255), nullable=True)

    user_id: Mapped[UuidNull]
    user_origin: Mapped[str | None] = mapped_column(String(32), nullable=True)
    user_confidence: Mapped[str | None] = mapped_column(String(32), nullable=True)

    confidence: Mapped[str] = mapped_column(String(32), nullable=False)
    origin: Mapped[str] = mapped_column(String(32), nullable=False)
    talk_stats: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    __table_args__ = (
        Index("ix_participants_revision", "speaker_revision_id"),
        Index("ix_participants_user_id", "user_id", postgresql_where=text("user_id IS NOT NULL")),
    )


class SpeakerClusterOrm(EntityMixin, Base):
    __tablename__ = "speaker_clusters"

    recording_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    speaker_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("speaker_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    timeline_revision_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    cluster_key: Mapped[str] = mapped_column(String(128), nullable=False)
    display_label: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_speaker_keys: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)

    participant_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("participants.id", ondelete="SET NULL"),
        nullable=True,
    )
    binding_confidence: Mapped[str] = mapped_column(String(32), nullable=False)
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_mixed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    talk_stats: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    __table_args__ = (UniqueConstraint("speaker_revision_id", "cluster_key", name="uq_speaker_clusters_rev_key"),)


class ParticipantEvidenceOrm(EntityMixin, Base):
    __tablename__ = "participant_evidences"

    speaker_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("speaker_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    participant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("participants.id", ondelete="CASCADE"),
        nullable=False,
    )
    evidence_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("evidences.id", ondelete="CASCADE"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(TEXT, nullable=False)

    __table_args__ = (
        UniqueConstraint("participant_id", "evidence_id", name="uq_participant_evidences_pair"),
        Index("ix_participant_evidences_revision", "speaker_revision_id"),
    )


class SpeakerClusterEvidenceOrm(EntityMixin, Base):
    __tablename__ = "speaker_cluster_evidences"

    speaker_revision_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("speaker_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    speaker_cluster_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("speaker_clusters.id", ondelete="CASCADE"),
        nullable=False,
    )
    evidence_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("evidences.id", ondelete="CASCADE"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(TEXT, nullable=False)

    __table_args__ = (
        UniqueConstraint("speaker_cluster_id", "evidence_id", name="uq_speaker_cluster_evidences_pair"),
        Index("ix_speaker_cluster_evidences_revision", "speaker_revision_id"),
    )


class SpeakerRevisionOrm(EntityMixin, VersionedMixin, Base):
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
    number: Mapped[int] = mapped_column(nullable=False)

    talk_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    resolution_meta: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    participants: Mapped[list[ParticipantOrm]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    clusters: Mapped[list[SpeakerClusterOrm]] = relationship(cascade="all, delete-orphan", lazy="selectin")

    __table_args__ = (
        UniqueConstraint("recording_id", "number", name="uq_speaker_revisions_recording_number"),
        Index("ix_speaker_revisions_timeline", "timeline_revision_id"),
    )
