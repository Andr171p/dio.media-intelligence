from typing import Self

from uuid import UUID

from ddf.application.realtime import Event, RealtimePublisher
from ddf.infra.cache.redis import RedisCache
from ddf.infra.cache.redis.serializers import OrJsonSerializer
from redis.asyncio import Redis

from src.application.progress import ProgressSnapshot, progress_room

_DEFAULT_PROGRESS_TTL_SEC = 24 * 60 * 60


class RedisProgressTracker:
    def __init__(
        self,
        cache: RedisCache[ProgressSnapshot],
        realtime_publisher: RealtimePublisher[ProgressSnapshot],
        *,
        key_prefix: str = "mi:progress",
    ) -> None:
        self._cache = cache
        self._realtime_publisher = realtime_publisher
        self._key_prefix = key_prefix

    @classmethod
    def from_redis(
        cls,
        redis: Redis,
        realtime_publisher: RealtimePublisher[ProgressSnapshot],
        *,
        ttl: int = _DEFAULT_PROGRESS_TTL_SEC,
        key_prefix: str = "mi:progress",
    ) -> Self:
        cache = RedisCache(redis, OrJsonSerializer(ProgressSnapshot), ttl=ttl)
        return cls(cache, realtime_publisher, key_prefix=key_prefix)

    def _key(self, entity_type: str, entity_id: UUID) -> str:
        return f"{self._key_prefix}:{entity_type}:{entity_id}"

    async def get(self, entity_type: str, entity_id: UUID) -> ProgressSnapshot | None:
        return await self._cache.get(self._key(entity_type, entity_id))

    async def publish(self, snapshot: ProgressSnapshot) -> None:
        await self._cache.set(self._key(snapshot.entity_type, snapshot.entity_id), snapshot)
        event = Event[ProgressSnapshot](
            type=f"{snapshot.entity_type}.progress",
            payload=snapshot,
            occurred_at=snapshot.updated_at,
        )
        await self._realtime_publisher(
            event,
            to=progress_room(snapshot.entity_type, snapshot.entity_id),
        )


__all__ = ["RedisProgressTracker"]
