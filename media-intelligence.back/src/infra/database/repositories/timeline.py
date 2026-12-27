"""SQLAlchemy-репозиторий ревизии Timeline, снимка источников и элементов шкалы."""

from typing import override

from collections.abc import Sequence
from uuid import UUID

from ddf.application.exceptions import ConcurrentModificationError
from ddf.infra.database.sqlalchemy import DataMapper, SqlAlchemyRepository
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from src.domain.timeline import (
    TimelineItem,
    TimelineItemKind,
    TimelineRevision,
    TimelineRevisionSource,
    TimelineRevisionStatus,
)
from src.infra.database.models import TimelineItemOrm, TimelineRevisionOrm, TimelineRevisionSourceOrm

_ITEM_INSERT_BATCH_SIZE = 500


class TimelineRevisionMapper(DataMapper[TimelineRevision, TimelineRevisionOrm]):
    def to_model(self, entity: TimelineRevision) -> TimelineRevisionOrm:
        return TimelineRevisionOrm(
            id=entity.id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
            version=entity.version,
            recording_id=entity.recording_id,
            organization_id=entity.organization_id,
            status=entity.status.value,
            previous_revision_id=entity.previous_revision_id,
        )

    def from_model(self, model: TimelineRevisionOrm) -> TimelineRevision:
        return TimelineRevision(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
            version=model.version,
            recording_id=model.recording_id,
            organization_id=model.organization_id,
            status=TimelineRevisionStatus(model.status),
            previous_revision_id=model.previous_revision_id,
        )


class TimelineRevisionSourceMapper(DataMapper[TimelineRevisionSource, TimelineRevisionSourceOrm]):
    def to_model(self, entity: TimelineRevisionSource) -> TimelineRevisionSourceOrm:
        return TimelineRevisionSourceOrm(
            id=entity.id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
            timeline_revision_id=entity.timeline_revision_id,
            source_id=entity.source_id,
            position=entity.position,
            offset_ms=entity.offset_ms,
            duration_ms=entity.duration_ms,
            processing_job_id=entity.processing_job_id,
            transcript_asset_id=entity.transcript_asset_id,
            timeline_asset_id=entity.timeline_asset_id,
        )

    def from_model(self, model: TimelineRevisionSourceOrm) -> TimelineRevisionSource:
        return TimelineRevisionSource(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
            timeline_revision_id=model.timeline_revision_id,
            source_id=model.source_id,
            position=model.position,
            offset_ms=model.offset_ms,
            duration_ms=model.duration_ms,
            processing_job_id=model.processing_job_id,
            transcript_asset_id=model.transcript_asset_id,
            timeline_asset_id=model.timeline_asset_id,
        )


class TimelineItemMapper(DataMapper[TimelineItem, TimelineItemOrm]):
    def to_model(self, entity: TimelineItem) -> TimelineItemOrm:
        return TimelineItemOrm(
            id=entity.id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
            timeline_revision_id=entity.timeline_revision_id,
            recording_id=entity.recording_id,
            source_id=entity.source_id,
            kind=entity.kind.value,
            start_ms=entity.start_ms,
            end_ms=entity.end_ms,
            speaker_key=entity.speaker_key,
            text=entity.text,
            payload=dict(entity.payload),
            import_key=entity.import_key,
        )

    def from_model(self, model: TimelineItemOrm) -> TimelineItem:
        return TimelineItem(
            id=model.id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
            timeline_revision_id=model.timeline_revision_id,
            recording_id=model.recording_id,
            source_id=model.source_id,
            kind=TimelineItemKind(model.kind),
            start_ms=model.start_ms,
            end_ms=model.end_ms,
            speaker_key=model.speaker_key,
            text=model.text,
            payload=model.payload,
            import_key=model.import_key,
        )


class SqlAlchemyTimelineRevisionRepository(SqlAlchemyRepository[TimelineRevision, TimelineRevisionOrm]):
    model = TimelineRevisionOrm
    data_mapper = TimelineRevisionMapper()
    source_mapper = TimelineRevisionSourceMapper()
    item_mapper = TimelineItemMapper()

    @override
    async def update(self, revision: TimelineRevision) -> None:
        expected_version = revision.version - 1
        model = self.data_mapper.to_model(revision)

        stmt = (
            update(TimelineRevisionOrm)
            .where(TimelineRevisionOrm.id == revision.id, TimelineRevisionOrm.version == expected_version)
            .values(
                updated_at=revision.updated_at,
                deleted_at=revision.deleted_at,
                version=revision.version,
                status=model.status,
                previous_revision_id=model.previous_revision_id,
            )
            .returning(TimelineRevisionOrm.version)
        )
        result = await self._session.execute(stmt)

        if result.scalar_one_or_none() is None:
            raise ConcurrentModificationError(
                f"TimelineRevision {revision.id!r} has been concurrently modified "
                f"(expected version: {expected_version}).",
            )

    async def add_items(self, revision_id: UUID, items: Sequence[TimelineItem]) -> None:
        if not items:
            return

        rows = []
        for item in items:
            model = self.item_mapper.to_model(item)
            rows.append(
                {
                    "id": model.id,
                    "created_at": model.created_at,
                    "updated_at": model.updated_at,
                    "deleted_at": model.deleted_at,
                    "timeline_revision_id": revision_id,
                    "recording_id": model.recording_id,
                    "source_id": model.source_id,
                    "kind": model.kind,
                    "start_ms": model.start_ms,
                    "end_ms": model.end_ms,
                    "speaker_key": model.speaker_key,
                    "text": model.text,
                    "payload": model.payload,
                    "import_key": model.import_key,
                },
            )

        for offset in range(0, len(rows), _ITEM_INSERT_BATCH_SIZE):
            batch = rows[offset : offset + _ITEM_INSERT_BATCH_SIZE]
            stmt = insert(TimelineItemOrm).values(batch)
            stmt = stmt.on_conflict_do_nothing(index_elements=["timeline_revision_id", "import_key"])
            await self._session.execute(stmt)

        await self._session.flush()

    async def add_revision_sources(
        self,
        revision_id: UUID,
        sources: Sequence[TimelineRevisionSource],
    ) -> None:
        if not sources:
            return

        rows = []
        for source in sources:
            model = self.source_mapper.to_model(source)
            rows.append(
                {
                    "id": model.id,
                    "created_at": model.created_at,
                    "updated_at": model.updated_at,
                    "deleted_at": model.deleted_at,
                    "timeline_revision_id": revision_id,
                    "source_id": model.source_id,
                    "position": model.position,
                    "offset_ms": model.offset_ms,
                    "duration_ms": model.duration_ms,
                    "processing_job_id": model.processing_job_id,
                    "transcript_asset_id": model.transcript_asset_id,
                    "timeline_asset_id": model.timeline_asset_id,
                },
            )

        stmt = insert(TimelineRevisionSourceOrm).values(rows)
        stmt = stmt.on_conflict_do_nothing(index_elements=["timeline_revision_id", "source_id"])
        await self._session.execute(stmt)
        await self._session.flush()

    async def list_items(
        self,
        revision_id: UUID,
        *,
        start_ms: int | None,
        end_ms: int | None,
        limit: int,
    ) -> list[TimelineItem]:
        stmt = select(TimelineItemOrm).where(
            TimelineItemOrm.timeline_revision_id == revision_id,
            TimelineItemOrm.deleted_at.is_(None),
        )
        if start_ms is not None:
            stmt = stmt.where(TimelineItemOrm.start_ms >= start_ms)
        if end_ms is not None:
            stmt = stmt.where(TimelineItemOrm.start_ms < end_ms)

        stmt = stmt.order_by(TimelineItemOrm.start_ms, TimelineItemOrm.id).limit(limit)
        result = await self._session.execute(stmt)
        return [self.item_mapper.from_model(model) for model in result.scalars().all()]

    async def list_all_items(self, revision_id: UUID) -> list[TimelineItem]:
        stmt = (
            select(TimelineItemOrm)
            .where(
                TimelineItemOrm.timeline_revision_id == revision_id,
                TimelineItemOrm.deleted_at.is_(None),
            )
            .order_by(TimelineItemOrm.start_ms, TimelineItemOrm.id)
        )
        result = await self._session.execute(stmt)
        return [self.item_mapper.from_model(model) for model in result.scalars().all()]
