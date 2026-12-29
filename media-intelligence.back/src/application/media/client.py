from typing import Protocol, cast

from collections.abc import AsyncIterator, Mapping
from contextvars import ContextVar, Token
from uuid import UUID

from werkzeug.local import LocalProxy

from .dtos import MediaAsset, MediaDownloadGrant, MediaProcessingJob, ProcessingOperation


class MediaClient(Protocol):
    async def get_asset(self, asset_id: UUID) -> MediaAsset:
        """Возвращает ``MediaAsset`` или выбрасывает ``NotFoundError``."""

    async def resolve_download(self, asset_id: UUID) -> MediaDownloadGrant:
        """Создаёт временный URL для скачивания объекта."""

    def stream_asset(self, grant: MediaDownloadGrant) -> AsyncIterator[bytes]: ...

    async def create_processing_job(
        self,
        asset_id: UUID,
        *,
        operation: ProcessingOperation,
        params: Mapping[str, object] | None = None,
    ) -> MediaProcessingJob: ...

    async def get_processing_job(self, asset_id: UUID, job_id: UUID) -> MediaProcessingJob: ...

    async def cancel_processing_job(self, asset_id: UUID, job_id: UUID) -> MediaProcessingJob: ...


_media_client_var: ContextVar[MediaClient] = ContextVar("media_client")

media_client: MediaClient = cast(
    MediaClient,
    LocalProxy(
        _media_client_var,
        unbound_message="MediaClient is not initialized. Check the FastAPI lifespan or test fixtures.",
    ),
)


def bind_media_client(client: MediaClient) -> Token[MediaClient]:
    return _media_client_var.set(client)


__all__ = ["MediaClient", "bind_media_client", "media_client"]
