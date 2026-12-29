from typing import ClassVar

import base64
import binascii
from collections.abc import Sequence
from uuid import UUID

import orjson
from ddf.application.dtos import CursorPagination, OffsetPagination, Page, Pagination, Sort, create_page
from ddf.infra.database.sqlalchemy import SqlAlchemyRepository, update_versioned
from ddf.infra.database.sqlalchemy.utils import paginate
from sqlalchemy import Select, and_, delete, or_, select

from src.application.timeline.exceptions import InvalidTimelineCursorError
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


def _encode_timeline_cursor(start_ms: int, item_id: UUID) -> str:
    raw = orjson.dumps({"s": start_ms, "i": str(item_id)})
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _decode_timeline_cursor(cursor: str) -> tuple[int, UUID]:
    try:
        padding = "=" * (-len(cursor) % 4)
        raw = base64.b64decode((cursor + padding).encode("ascii"), altchars=b"-_", validate=True)
        data = orjson.loads(raw)
        start_ms = data["s"]
        item_id = UUID(str(data["i"]))
        if not isinstance(start_ms, int) or start_ms < 0:
            raise ValueError("Invalid start_ms in cursor")
        return start_ms, item_id
    except (binascii.Error, KeyError, TypeError, ValueError, orjson.JSONDecodeError) as exc:
        raise InvalidTimelineCursorError("Invalid timeline pagination cursor.") from exc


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
        self._session.add_all([_item_mapper.to_model(item) for item in items])
        await self._session.flush()

    async def list_items(
        self,
        timeline_revision_id: UUID,
        *,
        kind: TimelineItemKind | None = None,
        from_ms: int | None = None,
        to_ms: int | None = None,
    ) -> tuple[TimelineItem, ...]:
        stmt = _build_items_stmt(
            timeline_revision_id,
            kind=kind,
            from_ms=from_ms,
            to_ms=to_ms,
        ).order_by(TimelineItemOrm.start_ms.asc(), TimelineItemOrm.id.asc())
        rows = await self._session.scalars(stmt)
        return tuple(_item_mapper.from_model(row) for row in rows.all())

    async def find_items(
        self,
        timeline_revision_id: UUID,
        pagination: Pagination,
        *,
        kind: TimelineItemKind | None = None,
        from_ms: int | None = None,
        to_ms: int | None = None,
    ) -> Page[TimelineItem]:
        stmt = _build_items_stmt(
            timeline_revision_id,
            kind=kind,
            from_ms=from_ms,
            to_ms=to_ms,
        )
        if isinstance(pagination, OffsetPagination):
            return await paginate(
                session=self._session,
                model=TimelineItemOrm,
                stmt=stmt,
                pagination=pagination,
                from_model=_item_mapper.from_model,
                sort=Sort(field="start_ms", direction="asc"),
            )

        assert isinstance(pagination, CursorPagination)
        if pagination.cursor is not None:
            cursor_start_ms, cursor_id = _decode_timeline_cursor(pagination.cursor)
            stmt = stmt.where(
                or_(
                    TimelineItemOrm.start_ms > cursor_start_ms,
                    and_(TimelineItemOrm.start_ms == cursor_start_ms, TimelineItemOrm.id > cursor_id),
                ),
            )

        ordered = stmt.order_by(TimelineItemOrm.start_ms.asc(), TimelineItemOrm.id.asc()).limit(pagination.size + 1)
        models = list((await self._session.scalars(ordered)).all())
        has_next = len(models) > pagination.size
        page_models = models[: pagination.size]
        next_cursor = (
            _encode_timeline_cursor(page_models[-1].start_ms, page_models[-1].id) if has_next and page_models else None
        )
        items = [_item_mapper.from_model(model) for model in page_models]
        return create_page(pagination, items, next_cursor=next_cursor, has_next=has_next)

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
