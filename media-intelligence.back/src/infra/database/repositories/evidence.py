from typing import ClassVar

from uuid import UUID

from ddf.infra.database.sqlalchemy import SqlAlchemyRepository
from sqlalchemy import select

from src.domain.evidence import Evidence, EvidenceKind
from src.infra.database.models import EvidenceOrm


class EvidenceDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: Evidence) -> EvidenceOrm:
        return EvidenceOrm(
            id=entity.id,
            organization_id=entity.organization_id,
            recording_id=entity.recording_id,
            source_id=entity.source_id,
            timeline_revision_id=entity.timeline_revision_id,
            kind=entity.kind.value,
            content_hash=entity.content_hash,
            start_ms=entity.start_ms,
            end_ms=entity.end_ms,
            reference=dict(entity.reference),
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: EvidenceOrm) -> Evidence:
        return Evidence(
            id=model.id,
            organization_id=model.organization_id,
            recording_id=model.recording_id,
            source_id=model.source_id,
            timeline_revision_id=model.timeline_revision_id,
            kind=EvidenceKind(model.kind),
            content_hash=model.content_hash,
            start_ms=model.start_ms,
            end_ms=model.end_ms,
            reference=dict(model.reference),
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class SqlAlchemyEvidenceRepository(SqlAlchemyRepository[Evidence, EvidenceOrm]):
    model = EvidenceOrm
    data_mapper = EvidenceDataMapper()
    filter_whitelist: ClassVar[tuple[str, ...]] = (
        "organizationId",
        "recordingId",
        "timelineRevisionId",
        "kind",
        "startMs",
    )

    async def read_by_content_hash(self, timeline_revision_id: UUID, content_hash: str) -> Evidence | None:
        stmt = select(EvidenceOrm).where(
            EvidenceOrm.timeline_revision_id == timeline_revision_id,
            EvidenceOrm.content_hash == content_hash,
        )
        model = await self._session.scalar(stmt)
        return None if model is None else self.data_mapper.from_model(model)
