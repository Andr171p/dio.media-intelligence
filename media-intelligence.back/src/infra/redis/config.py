from urllib.parse import quote

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RedisConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="REDIS_")

    host: str = "localhost"
    port: int = 6382
    db: int = 0
    password: str | None = None
    socket_timeout: float = 5.0
    realtime_channel: str = Field(default="mi.realtime", description="Redis pub/sub канал realtime-событий")

    @property
    def uri(self) -> str:
        auth = f":{quote(self.password, safe='')}@" if self.password else ""
        return f"redis://{auth}{self.host}:{self.port}/{self.db}"


__all__ = ["RedisConfig"]
