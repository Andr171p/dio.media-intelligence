"""Команды создания записи и прикрепления источника."""

from datetime import UTC, datetime
from uuid import UUID

from ddf.application.outbox import OutboxStore, save_events_to_outbox
from ddf.application.uow import UnitOfWork

from src.application.auth import AuthUser
from src.application.media import AssetStatus, MediaAssetRepository
from src.domain.recordings import Recording, logic

from .access import read_owned_recording
from .dtos import AttachSourceDTO, CreateRecordingDTO
from .exceptions import AssetNotReadyError, UnsupportedAssetContentError
from .repositories import RecordingRepository

_ALLOWED_CONTENT_PREFIXES = ("audio/", "video/")


def _source_meta(asset_meta_filename: str, content_type: str, size_bytes: int) -> dict[str, object]:
    return {
        "filename": asset_meta_filename,
        "content_type": content_type,
        "size_bytes": size_bytes,
    }


async def create_recording(
    auth: AuthUser,
    dto: CreateRecordingDTO,
    *,
    recording_repository: RecordingRepository,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> Recording:
    """Создаёт черновик записи текущего пользователя."""

    recording = logic.create_recording(
        organization_id=auth.user.organization_id,
        created_by=auth.id,
        title=dto.title,
        description=dto.description,
        recorded_on=dto.recorded_on,
        language=dto.language,
        now=datetime.now(UTC),
    )
    await recording_repository.create(recording)
    await save_events_to_outbox(outbox, recording)
    await uow.commit()
    return recording


async def attach_source(
    auth: AuthUser,
    recording_id: UUID,
    dto: AttachSourceDTO,
    *,
    recording_repository: RecordingRepository,
    media_asset_repository: MediaAssetRepository,
    outbox: OutboxStore,
    uow: UnitOfWork,
) -> Recording:
    """Прикрепляет готовый Asset Media как источник записи."""

    recording = await read_owned_recording(
        auth,
        recording_id,
        recording_repository=recording_repository,
        for_update=True,
    )
    asset = await media_asset_repository.get_asset(dto.asset_id)

    if asset.status is not AssetStatus.READY or asset.meta is None:
        raise AssetNotReadyError(asset.id, status=asset.status.value)

    content_type = asset.meta.content_type
    if not content_type.startswith(_ALLOWED_CONTENT_PREFIXES):
        raise UnsupportedAssetContentError(asset.id, content_type=content_type)

    recording.attach_source(
        asset_id=asset.id,
        origin=dto.origin,
        capture=dto.capture,
        duration_ms=None,
        meta=_source_meta(asset.meta.filename, content_type, asset.meta.size_bytes),
        now=datetime.now(UTC),
    )
    await recording_repository.update(recording)
    await save_events_to_outbox(outbox, recording)
    await uow.commit()
    return recording
