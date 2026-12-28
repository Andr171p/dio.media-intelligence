from typing import Any

from collections.abc import Awaitable, Callable, Mapping

from ddf.application.context import use_context
from faststream import BaseMiddleware
from faststream.message import StreamMessage


def create_media_events_middleware(*, expected_namespace: str) -> type[BaseMiddleware]:
    """Отсекает события чужих ``namespace`` до открытия сессии БД и пробрасывает ``correlation_id``."""

    class MediaEventsMiddleware(BaseMiddleware):
        async def consume_scope(
            self,
            call_next: Callable[[StreamMessage[Any]], Awaitable[Any]],
            msg: StreamMessage[Any],
        ) -> Any:
            decoded = await msg.decode()
            correlation_id: str | None = None

            if isinstance(decoded, Mapping):
                payload = decoded.get("payload")
                if isinstance(payload, Mapping):
                    namespace = payload.get("namespace")
                    if isinstance(namespace, str) and namespace != expected_namespace:
                        return None

                raw_correlation = decoded.get("correlationId") or decoded.get("correlation_id")
                if isinstance(raw_correlation, str) and raw_correlation:
                    correlation_id = raw_correlation

            context = {"correlation_id": correlation_id} if correlation_id else {}
            with use_context(context):
                return await call_next(msg)

    return MediaEventsMiddleware


__all__ = ["create_media_events_middleware"]
