from typing import Any

from uuid import UUID

from ddf.infra.database.sqlalchemy import Base, EntityMixin
from ddf.infra.database.sqlalchemy.types import UuidNull
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from .mixins import VersionedMixin


class AnalysisProfileOrm(EntityMixin, VersionedMixin, Base):
    __tablename__ = "analysis_profiles"

    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    key: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)

    draft_config: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    draft_status: Mapped[str] = mapped_column(String(32), nullable=False)

    current_version_id: Mapped[UuidNull]
    current_version_number: Mapped[int] = mapped_column(nullable=False, default=0)

    __table_args__ = (UniqueConstraint("organization_id", "key", name="uq_analysis_profiles_org_key"),)


class AnalysisProfileVersionOrm(EntityMixin, Base):
    __tablename__ = "analysis_profile_versions"

    profile_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("analysis_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    version_number: Mapped[int] = mapped_column(nullable=False)
    format_version: Mapped[str] = mapped_column(String(64), nullable=False)
    compiler_version: Mapped[str] = mapped_column(String(64), nullable=False)

    config: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    compiled: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    __table_args__ = (
        UniqueConstraint("profile_id", "version_number", name="uq_analysis_profile_versions_profile_num"),
    )
