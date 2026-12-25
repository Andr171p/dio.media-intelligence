from typing import Literal

from collections.abc import Mapping
from http import HTTPStatus
from uuid import UUID

from ddf.application.exceptions import NotFoundError

from src.application.media import MediaAsset, MediaDownloadGrant, MediaProcessingJob
from src.infra.services.base import SrvBaseClient

from .config import SrvMediaConfig

type ProcessingOperation = Literal["transcribe", "ocr", "vision", "video_analysis"]


class SrvMediaClient(SrvBaseClient):
    def __init__(self, config: SrvMediaConfig) -> None:
        super().__init__(config)
        self._config = config

    @property
    def _headers(self) -> dict[str, str]:
        return {"X-Media-Namespace": self._config.namespace}

    async def get_asset(self, asset_id: UUID) -> MediaAsset:
        async with (
            self._get_token_session() as session,
            session.get(f"/api/service/v1/assets/{asset_id}", headers=self._headers) as response,
        ):
            if response.status == HTTPStatus.NOT_FOUND:
                raise NotFoundError(f"Media asset with {asset_id} not found.")

            response.raise_for_status()
            data = await response.json()

        return MediaAsset.model_validate(data)

    async def resolve_download(self, asset_id: UUID) -> MediaDownloadGrant:
        """Создаёт временный URL для скачивания объекта."""

        async with (
            self._get_token_session() as session,
            session.post(
                f"/api/service/v1/assets/{asset_id}/download",
                json={"disposition": "attachment"},
                headers=self._headers,
            ) as response,
        ):
            if response.status == HTTPStatus.NOT_FOUND:
                raise NotFoundError(f"Media asset with ID {asset_id} not found.")

            response.raise_for_status()
            data = await response.json()

        return MediaDownloadGrant.model_validate(data)

    async def create_processing_job(
        self,
        asset_id: UUID,
        *,
        operation: ProcessingOperation,
        params: Mapping[str, object] | None = None,
    ) -> MediaProcessingJob:
        async with (
            self._get_token_session() as session,
            session.post(
                f"/api/service/v1/assets/{asset_id}/processing-jobs",
                json={"operation": operation, "params": dict(params or {})},
                headers=self._headers,
            ) as response,
        ):
            response.raise_for_status()
            data = await response.json()

        return MediaProcessingJob.model_validate(data)

    async def get_processing_job(self, asset_id: UUID, job_id: UUID) -> MediaProcessingJob:
        async with (
            self._get_token_session() as session,
            session.get(
                f"/api/service/v1/assets/{asset_id}/processing-jobs/{job_id}",
                headers=self._headers,
            ) as response,
        ):
            if response.status == HTTPStatus.NOT_FOUND:
                raise NotFoundError(f"Media processing job with ID {job_id} not found")

            response.raise_for_status()
            data = await response.json()

        return MediaProcessingJob.model_validate(data)

    async def cancel_processing_job(self, asset_id: UUID, job_id: UUID) -> MediaProcessingJob:
        async with (
            self._get_token_session() as session,
            session.post(
                f"/api/service/v1/assets/{asset_id}/processing-jobs/{job_id}/cancel",
                headers=self._headers,
            ) as response,
        ):
            if response.status == HTTPStatus.NOT_FOUND:
                raise NotFoundError(f"Media processing job with ID {job_id} not found")

            response.raise_for_status()
            data = await response.json()

        return MediaProcessingJob.model_validate(data)
