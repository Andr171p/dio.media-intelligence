from datetime import UTC, datetime
from uuid import UUID

from ddf.application.events import EventStore
from ddf.application.outbox import OutboxStore
from ddf.application.uow import UnitOfWork
from ddf.domain.utils import apply_changes

from src.application.auth import AuthUser
from src.application.common.events import persist_domain_events
from src.application.media import AssetStatus, media_client
from src.application.progress import progress_tracker
from src.domain.recordings import Recording, RecordingSource, logic

from . import access
from .builders import build_recording_detail_dto, build_recording_source_response
from .dtos import (
    AttachSourceInputDTO,
    CreateRecordingDTO,
    RecordingDetailDTO,
    RecordingSourceResponse,
    UpdateRecordingDTO,
)
from .exceptions import MediaAssetNotReadyError
from .repositories import RecordingRepository

_NULLABLE_UPDATE_FIELDS: tuple[str, ...] = ("context", "language", "recorded_on")


async def _attach_verified_source(recording: Recording, dto: AttachSourceInputDTO, *, now: datetime) -> RecordingSource:
    asset = await media_client.get_asset(dto.asset_id)
    if asset.status is not AssetStatus.READY or asset.deleted_at is not None:
        raise MediaAssetNotReadyError(
            f"Media asset {dto.asset_id} is not ready for attachment (status={asset.status.value!r}).",
        )

    meta = asset.meta.model_dump(mode="json", by_alias=True) if asset.meta is not None else {}
    return recording.attach_source(
        asset_id=asset.id,
        origin=dto.origin,
        capture=dto.capture,
        duration_ms=dto.duration_ms,
        meta=meta,
        now=now,
    )


async def create_recording(
    auth: AuthUser,
    dto: CreateRecordingDTO,
    *,
    recording_repository: RecordingRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> RecordingDetailDTO:
    now = datetime.now(UTC)
    recording = logic.create_recording(
        organization_id=auth.user.organization_id,
        created_by=auth.id,
        title=dto.title.strip(),
        context=dto.context,
        recorded_on=dto.recorded_on,
        language=dto.language,
        effort=dto.effort,
        now=now,
    )

    for source_dto in dto.sources:
        await _attach_verified_source(recording, source_dto, now=now)

    await recording_repository.create(recording)
    await persist_domain_events(recording, event_store=event_store, outbox=outbox)
    await uow.commit()

    return build_recording_detail_dto(recording)


async def update_recording(
    auth: AuthUser,
    recording_id: UUID,
    dto: UpdateRecordingDTO,
    *,
    recording_repository: RecordingRepository,
    uow: UnitOfWork,
) -> RecordingDetailDTO:
    recording = await access.read_owned_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
        for_update=True,
    )

    now = datetime.now(UTC)
    apply_changes(
        recording,
        title=dto.title.strip() if dto.title is not None else None,
        context=dto.context,
        language=dto.language,
        recorded_on=dto.recorded_on,
        effort=dto.effort,
    )

    fields_to_clear = [
        field_name
        for field_name in _NULLABLE_UPDATE_FIELDS
        if field_name in dto.model_fields_set
        and getattr(dto, field_name) is None
        and getattr(recording, field_name) is not None
    ]

    for field_name in fields_to_clear:
        setattr(recording, field_name, None)

    if fields_to_clear:
        recording.updated_at = now

    await recording_repository.update(recording)
    await uow.commit()

    progress = (
        await progress_tracker.get("recording", recording.id)
        if recording.active_preparation_id is not None
        else None
    )
    return build_recording_detail_dto(recording, progress=progress)


async def attach_recording_source(
    auth: AuthUser,
    recording_id: UUID,
    dto: AttachSourceInputDTO,
    *,
    recording_repository: RecordingRepository,
    event_store: EventStore,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> RecordingSourceResponse:
    recording = await access.read_owned_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
        for_update=True,
    )

    now = datetime.now(UTC)
    source = await _attach_verified_source(recording, dto, now=now)

    await recording_repository.update(recording)
    await persist_domain_events(recording, event_store=event_store, outbox=outbox)
    await uow.commit()

    return build_recording_source_response(source)


__all__ = ["attach_recording_source", "create_recording", "update_recording"]
