from collections.abc import AsyncIterator, Mapping
from http import HTTPStatus
from uuid import UUID

import aiohttp
from ddf.application.exceptions import NotFoundError

from src.application.media.dtos import MediaAsset, MediaDownloadGrant, MediaProcessingJob, ProcessingOperation
from src.infra.services.base import SrvBaseClient

from .config import S3_CONNECTOR_LIMIT, S3_CONNECTOR_LIMIT_PER_HOST, S3_DNS_CACHE_TTL_SEC, SrvMediaConfig


class SrvMediaClient(SrvBaseClient):
    def __init__(self, config: SrvMediaConfig) -> None:
        super().__init__(config)
        self._config: SrvMediaConfig = config
        self._s3_session: aiohttp.ClientSession | None = None

    @property
    def _headers(self) -> dict[str, str]:
        return {"X-Media-Namespace": self._config.namespace}

    def _get_s3_session(self) -> aiohttp.ClientSession:
        """Ленивая инициализация HTTP пула соединений для прямого скачивания из S3."""

        if self._s3_session is None or self._s3_session.closed:
            connector = aiohttp.TCPConnector(
                limit=S3_CONNECTOR_LIMIT,
                limit_per_host=S3_CONNECTOR_LIMIT_PER_HOST,
                ttl_dns_cache=S3_DNS_CACHE_TTL_SEC,
            )
            timeout = aiohttp.ClientTimeout(
                total=None,
                sock_connect=self._config.download_connect_timeout,
                sock_read=self._config.download_sock_read_timeout,
            )
            self._s3_session = aiohttp.ClientSession(connector=connector, timeout=timeout)

        return self._s3_session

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

    async def stream_asset(self, grant: MediaDownloadGrant) -> AsyncIterator[bytes]:
        """Потоковое чтения объекта из S3 по выданному гранту."""

        session = self._get_s3_session()

        async with session.get(str(grant.url), headers=grant.headers) as response:
            response.raise_for_status()

            async for chunk in response.content.iter_chunked(self._config.download_chunk_size):
                if chunk:
                    yield chunk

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
