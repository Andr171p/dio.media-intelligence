"""Чтение медиа-объектов Media."""

from typing import Protocol

from uuid import UUID

from .dtos import MediaAsset


class MediaAssetRepository(Protocol):
    async def get_asset(self, asset_id: UUID) -> MediaAsset: ...


__all__ = ["MediaAssetRepository"]
