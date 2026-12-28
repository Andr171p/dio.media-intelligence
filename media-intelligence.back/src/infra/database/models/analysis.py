from typing import Any

from uuid import UUID

from ddf.infra.database.sqlalchemy import Base, EntityMixin
from ddf.infra.database.sqlalchemy.types import DatetimeTzNull, StrNull
from sqlalchemy import Boolean, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from .mixins import VersionedMixin


class AnalysisRunOrm(EntityMixin, VersionedMixin, Base):
    __tablename__ = "analysis_runs"

    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    requested_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    profile_version_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("analysis_profile_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )

    requested_recording_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    effort: Mapped[str] = mapped_column(String(32), nullable=False)

    inputs: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    user_context: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    model_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    policy_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    checkpoint: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    cache_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    limitation: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    status: Mapped[str] = mapped_column(String(32), nullable=False)

    started_at: Mapped[DatetimeTzNull]
    cancellation_requested_at: Mapped[DatetimeTzNull]
    finished_at: Mapped[DatetimeTzNull]
    failure_code: Mapped[StrNull]

    __table_args__ = (
        Index("ix_analysis_runs_org_created", "organization_id", "created_at"),
        Index("ix_analysis_runs_requested_by", "requested_by", "created_at"),
        Index(
            "ix_analysis_runs_cache_key",
            "organization_id",
            "cache_key",
            postgresql_where=text("cache_key IS NOT NULL"),
        ),
        Index("ix_analysis_runs_requested_recordings", "requested_recording_ids", postgresql_using="gin"),
    )


class FindingOrm(EntityMixin, Base):
    __tablename__ = "findings"

    analysis_run_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    section_key: Mapped[str] = mapped_column(String(128), nullable=False)
    position: Mapped[int] = mapped_column(nullable=False, default=0)

    status: Mapped[str] = mapped_column(String(32), nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    is_provisional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    __table_args__ = (Index("ix_findings_run_section_pos", "analysis_run_id", "section_key", "position"),)


class FindingEvidenceOrm(EntityMixin, Base):
    __tablename__ = "finding_evidences"

    finding_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("findings.id", ondelete="CASCADE"),
        nullable=False,
    )
    evidence_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("evidences.id", ondelete="CASCADE"),
        nullable=False,
    )
    relation: Mapped[str] = mapped_column(String(32), nullable=False)

    __table_args__ = (
        UniqueConstraint("finding_id", "evidence_id", "relation", name="uq_finding_evidences_pair"),
        Index("ix_finding_evidences_evidence", "evidence_id"),
    )
