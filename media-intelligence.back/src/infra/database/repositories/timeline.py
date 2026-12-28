from typing import ClassVar

from collections.abc import Sequence
from uuid import UUID

from ddf.infra.database.sqlalchemy import SqlAlchemyRepository, update_versioned
from sqlalchemy import delete, select

from src.domain.timeline import (
    TimelineChapter,
    TimelineItem,
    TimelineItemKind,
    TimelineRevision,
    TimelineRevisionSource,
    TimelineRevisionStatus,
)
from src.infra.database.models import (
    TimelineChapterOrm,
    TimelineItemOrm,
    TimelineRevisionOrm,
    TimelineRevisionSourceOrm,
)


class TimelineRevisionDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: TimelineRevision) -> TimelineRevisionOrm:
        return TimelineRevisionOrm(
            id=entity.id,
            recording_id=entity.recording_id,
            organization_id=entity.organization_id,
            status=entity.status.value,
            previous_revision_id=entity.previous_revision_id,
            version=entity.version,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: TimelineRevisionOrm) -> TimelineRevision:
        return TimelineRevision(
            id=model.id,
            recording_id=model.recording_id,
            organization_id=model.organization_id,
            status=TimelineRevisionStatus(model.status),
            previous_revision_id=model.previous_revision_id,
            version=model.version,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class TimelineRevisionSourceDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: TimelineRevisionSource) -> TimelineRevisionSourceOrm:
        return TimelineRevisionSourceOrm(
            id=entity.id,
            timeline_revision_id=entity.timeline_revision_id,
            source_id=entity.source_id,
            position=entity.position,
            offset_ms=entity.offset_ms,
            duration_ms=entity.duration_ms,
            processing_job_id=entity.processing_job_id,
            transcript_asset_id=entity.transcript_asset_id,
            timeline_asset_id=entity.timeline_asset_id,
            speaker_overlaps=[dict(item) for item in entity.speaker_overlaps],
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: TimelineRevisionSourceOrm) -> TimelineRevisionSource:
        return TimelineRevisionSource(
            id=model.id,
            timeline_revision_id=model.timeline_revision_id,
            source_id=model.source_id,
            position=model.position,
            offset_ms=model.offset_ms,
            duration_ms=model.duration_ms,
            processing_job_id=model.processing_job_id,
            transcript_asset_id=model.transcript_asset_id,
            timeline_asset_id=model.timeline_asset_id,
            speaker_overlaps=tuple(dict(item) for item in model.speaker_overlaps),
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class TimelineItemDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: TimelineItem) -> TimelineItemOrm:
        return TimelineItemOrm(
            id=entity.id,
            timeline_revision_id=entity.timeline_revision_id,
            recording_id=entity.recording_id,
            source_id=entity.source_id,
            kind=entity.kind.value,
            start_ms=entity.start_ms,
            end_ms=entity.end_ms,
            import_key=entity.import_key,
            speaker_key=entity.speaker_key,
            text=entity.text,
            payload=dict(entity.payload),
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: TimelineItemOrm) -> TimelineItem:
        return TimelineItem(
            id=model.id,
            timeline_revision_id=model.timeline_revision_id,
            recording_id=model.recording_id,
            source_id=model.source_id,
            kind=TimelineItemKind(model.kind),
            start_ms=model.start_ms,
            end_ms=model.end_ms,
            import_key=model.import_key,
            speaker_key=model.speaker_key,
            text=model.text,
            payload=dict(model.payload),
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


class TimelineChapterDataMapper:
    # noinspection PyMethodMayBeStatic
    def to_model(self, entity: TimelineChapter) -> TimelineChapterOrm:
        return TimelineChapterOrm(
            id=entity.id,
            timeline_revision_id=entity.timeline_revision_id,
            recording_id=entity.recording_id,
            position=entity.position,
            start_ms=entity.start_ms,
            end_ms=entity.end_ms,
            title=entity.title,
            summary=entity.summary,
            preview_item_id=entity.preview_item_id,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            deleted_at=entity.deleted_at,
        )

    # noinspection PyMethodMayBeStatic
    def from_model(self, model: TimelineChapterOrm) -> TimelineChapter:
        return TimelineChapter(
            id=model.id,
            timeline_revision_id=model.timeline_revision_id,
            recording_id=model.recording_id,
            position=model.position,
            start_ms=model.start_ms,
            end_ms=model.end_ms,
            title=model.title,
            summary=model.summary,
            preview_item_id=model.preview_item_id,
            created_at=model.created_at,
            updated_at=model.updated_at,
            deleted_at=model.deleted_at,
        )


_rev_source_mapper = TimelineRevisionSourceDataMapper()
_item_mapper = TimelineItemDataMapper()
_chapter_mapper = TimelineChapterDataMapper()


class SqlAlchemyTimelineRevisionRepository(SqlAlchemyRepository[TimelineRevision, TimelineRevisionOrm]):
    model = TimelineRevisionOrm
    data_mapper = TimelineRevisionDataMapper()
    filter_whitelist: ClassVar[tuple[str, ...]] = ("recordingId", "organizationId", "status", "createdAt")

    async def update(self, entity: TimelineRevision) -> None:
        await update_versioned(
            self._session,
            entity,
            data_mapper=self.data_mapper,
            model_cls=self.model,
        )

    async def add_sources(self, sources: Sequence[TimelineRevisionSource]) -> None:
        if not sources:
            return
        self._session.add_all([_rev_source_mapper.to_model(source) for source in sources])
        await self._session.flush()

    async def list_sources(self, timeline_revision_id: UUID) -> tuple[TimelineRevisionSource, ...]:
        stmt = (
            select(TimelineRevisionSourceOrm)
            .where(TimelineRevisionSourceOrm.timeline_revision_id == timeline_revision_id)
            .order_by(TimelineRevisionSourceOrm.position.asc())
        )
        results = await self._session.scalars(stmt)
        return tuple(_rev_source_mapper.from_model(row) for row in results.all())

    async def add_items(self, items: Sequence[TimelineItem]) -> None:
        if not items:
            return
        self._session.add_all([_item_mapper.to_model(item) for item in items])
        await self._session.flush()

    async def replace_chapters(
        self,
        timeline_revision_id: UUID,
        chapters: Sequence[TimelineChapter],
    ) -> None:
        await self._session.execute(
            delete(TimelineChapterOrm).where(TimelineChapterOrm.timeline_revision_id == timeline_revision_id),
        )
        if chapters:
            self._session.add_all([_chapter_mapper.to_model(chapter) for chapter in chapters])
        await self._session.flush()

    async def list_chapters(self, timeline_revision_id: UUID) -> tuple[TimelineChapter, ...]:
        stmt = (
            select(TimelineChapterOrm)
            .where(TimelineChapterOrm.timeline_revision_id == timeline_revision_id)
            .order_by(TimelineChapterOrm.position.asc())
        )
        results = await self._session.scalars(stmt)
        return tuple(_chapter_mapper.from_model(row) for row in results.all())
