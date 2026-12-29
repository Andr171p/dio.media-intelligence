from uuid import UUID

from ddf.application.dsl import Condition, Expression, Group, Search
from ddf.application.dtos import CursorPagination, Page, Pagination, Sort
from ddf.application.events import EventStore, StoredEvent

from src.application.auth import AuthUser
from src.application.progress import progress_tracker
from src.domain.recordings import RecordingStatus

from . import access
from .builders import build_recording_detail_dto, build_recording_summary_dto
from .dtos import RecordingDetailDTO, RecordingFilterDTO, RecordingSummaryDTO
from .repositories import RecordingRepository


async def get_recording(
    auth: AuthUser,
    recording_id: UUID,
    *,
    recording_repository: RecordingRepository,
) -> RecordingDetailDTO:
    recording = await access.read_owned_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
    )
    progress = (
        await progress_tracker.get("recording", recording.id)
        if recording.active_preparation_id is not None or recording.status is RecordingStatus.PROCESSING
        else None
    )
    return build_recording_detail_dto(recording, progress=progress)


async def list_recordings(
    auth: AuthUser,
    pagination: Pagination,
    *,
    filters: RecordingFilterDTO | None = None,
    sort: Sort | None = None,
    recording_repository: RecordingRepository,
) -> Page[RecordingSummaryDTO]:
    conditions: list[Expression] = [Condition(field="createdBy", op="$eq", value=auth.id)]

    if filters is not None:
        if filters.status is not None:
            conditions.append(Condition(field="status", op="$eq", value=filters.status.value))
        if filters.search is not None:
            conditions.append(Search(query=filters.search))

    query_expr: Expression = conditions[0] if len(conditions) == 1 else Group(op="$and", filters=tuple(conditions))
    effective_sort = sort or Sort(field="createdAt", direction="desc")

    page = await recording_repository.find(pagination, query=query_expr, sort=effective_sort)
    return page.map(build_recording_summary_dto)


async def list_recording_events(
    auth: AuthUser,
    recording_id: UUID,
    pagination: CursorPagination,
    *,
    recording_repository: RecordingRepository,
    event_store: EventStore,
) -> Page[StoredEvent]:
    await access.read_owned_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
    )
    return await event_store.find(
        pagination,
        query=Condition(field="entityId", op="$eq", value=recording_id),
        sort=Sort(field="id", direction="asc"),
    )


__all__ = ["get_recording", "list_recording_events", "list_recordings"]
