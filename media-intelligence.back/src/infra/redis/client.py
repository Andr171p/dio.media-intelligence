from redis.asyncio import Redis

from .config import RedisConfig


def create_redis(config: RedisConfig) -> Redis:
    return Redis.from_url(
        config.uri,
        socket_timeout=config.socket_timeout,
        decode_responses=False,
    )


__all__ = ["create_redis"]
