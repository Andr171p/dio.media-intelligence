from typing import Any, ClassVar

from collections.abc import Sequence
from uuid import UUID

from ddf.application.dtos import CursorPagination, OffsetPagination, Page, Pagination, Sort
from ddf.infra.database.sqlalchemy import SqlAlchemyRepository, update_versioned
from ddf.infra.database.sqlalchemy.utils import paginate
from sqlalchemy import Select, and_, delete, insert, or_, select
from sqlalchemy.orm import defer

from src.application.timeline.dtos import TimelineFilterDTO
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
from src.infra.database.pagination import paginate_by_int_cursor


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


def _item_to_row(entity: TimelineItem) -> dict[str, Any]:
    return {
        "id": entity.id,
        "timeline_revision_id": entity.timeline_revision_id,
        "recording_id": entity.recording_id,
        "source_id": entity.source_id,
        "kind": entity.kind.value,
        "start_ms": entity.start_ms,
        "end_ms": entity.end_ms,
        "import_key": entity.import_key,
        "speaker_key": entity.speaker_key,
        "text": entity.text,
        "payload": dict(entity.payload),
        "created_at": entity.created_at,
        "updated_at": entity.updated_at,
        "deleted_at": entity.deleted_at,
    }


def _item_from_model(model: TimelineItemOrm, *, include_payload: bool = True) -> TimelineItem:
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
        payload=dict(model.payload) if include_payload else {},
        created_at=model.created_at,
        updated_at=model.updated_at,
        deleted_at=model.deleted_at,
    )


def _chapter_to_row(entity: TimelineChapter) -> dict[str, Any]:
    return {
        "id": entity.id,
        "timeline_revision_id": entity.timeline_revision_id,
        "recording_id": entity.recording_id,
        "position": entity.position,
        "start_ms": entity.start_ms,
        "end_ms": entity.end_ms,
        "title": entity.title,
        "summary": entity.summary,
        "preview_item_id": entity.preview_item_id,
        "created_at": entity.created_at,
        "updated_at": entity.updated_at,
        "deleted_at": entity.deleted_at,
    }


def _chapter_from_model(model: TimelineChapterOrm) -> TimelineChapter:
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


def _build_items_stmt(
    timeline_revision_id: UUID,
    *,
    kind: TimelineItemKind | None = None,
    from_ms: int | None = None,
    to_ms: int | None = None,
) -> Select[tuple[TimelineItemOrm]]:
    stmt = select(TimelineItemOrm).where(TimelineItemOrm.timeline_revision_id == timeline_revision_id)
    if kind is not None:
        stmt = stmt.where(TimelineItemOrm.kind == kind.value)
    if from_ms is not None:
        stmt = stmt.where(
            or_(
                TimelineItemOrm.end_ms >= from_ms,
                and_(TimelineItemOrm.end_ms.is_(None), TimelineItemOrm.start_ms >= from_ms),
            ),
        )
    if to_ms is not None:
        stmt = stmt.where(TimelineItemOrm.start_ms <= to_ms)
    return stmt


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

    async def clear_revision_contents(self, timeline_revision_id: UUID) -> None:
        await self._session.execute(
            delete(TimelineChapterOrm).where(TimelineChapterOrm.timeline_revision_id == timeline_revision_id),
        )
        await self._session.execute(
            delete(TimelineItemOrm).where(TimelineItemOrm.timeline_revision_id == timeline_revision_id),
        )
        await self._session.execute(
            delete(TimelineRevisionSourceOrm).where(
                TimelineRevisionSourceOrm.timeline_revision_id == timeline_revision_id,
            ),
        )
        await self._session.flush()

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
        await self._session.execute(insert(TimelineItemOrm), [_item_to_row(item) for item in items])

    async def list_items(
        self,
        timeline_revision_id: UUID,
        *,
        kind: TimelineItemKind | None = None,
        from_ms: int | None = None,
        to_ms: int | None = None,
        include_payload: bool = True,
    ) -> tuple[TimelineItem, ...]:
        stmt = _build_items_stmt(
            timeline_revision_id,
            kind=kind,
            from_ms=from_ms,
            to_ms=to_ms,
        ).order_by(TimelineItemOrm.start_ms.asc(), TimelineItemOrm.id.asc())

        if not include_payload:
            stmt = stmt.options(defer(TimelineItemOrm.payload))

        rows = await self._session.scalars(stmt)
        return tuple(_item_from_model(row, include_payload=include_payload) for row in rows.all())

    async def find_items(
        self,
        timeline_revision_id: UUID,
        pagination: Pagination,
        *,
        filters: TimelineFilterDTO | None = None,
    ) -> Page[TimelineItem]:
        stmt = _build_items_stmt(
            timeline_revision_id,
            kind=filters.kind if filters is not None else None,
            from_ms=filters.from_ms if filters is not None else None,
            to_ms=filters.to_ms if filters is not None else None,
        )
        if isinstance(pagination, OffsetPagination):
            return await paginate(
                session=self._session,
                model=TimelineItemOrm,
                stmt=stmt,
                pagination=pagination,
                from_model=_item_from_model,
                sort=Sort(field="start_ms", direction="asc"),
            )

        assert isinstance(pagination, CursorPagination)
        return await paginate_by_int_cursor(
            self._session,
            stmt,
            pagination,
            sort_column=TimelineItemOrm.start_ms,
            id_column=TimelineItemOrm.id,
            from_model=_item_from_model,
        )

    async def replace_chapters(
        self,
        timeline_revision_id: UUID,
        chapters: Sequence[TimelineChapter],
    ) -> None:
        await self._session.execute(
            delete(TimelineChapterOrm).where(TimelineChapterOrm.timeline_revision_id == timeline_revision_id),
        )
        if chapters:
            await self._session.execute(insert(TimelineChapterOrm), [_chapter_to_row(ch) for ch in chapters])

    async def list_chapters(self, timeline_revision_id: UUID) -> tuple[TimelineChapter, ...]:
        stmt = (
            select(TimelineChapterOrm)
            .where(TimelineChapterOrm.timeline_revision_id == timeline_revision_id)
            .order_by(TimelineChapterOrm.position.asc())
        )
        results = await self._session.scalars(stmt)
        return tuple(_chapter_from_model(row) for row in results.all())
