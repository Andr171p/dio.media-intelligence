from uuid import UUID

from ddf.application.realtime import Event, RealtimePublisher

from src.application.progress import ProgressSnapshot, progress_room


class InMemoryProgressTracker:
    def __init__(self, realtime_publisher: RealtimePublisher[ProgressSnapshot] | None = None) -> None:
        self._snapshots: dict[tuple[str, UUID], ProgressSnapshot] = {}
        self._realtime_publisher = realtime_publisher

    async def get(self, entity_type: str, entity_id: UUID) -> ProgressSnapshot | None:
        return self._snapshots.get((entity_type, entity_id))

    async def publish(self, snapshot: ProgressSnapshot) -> None:
        self._snapshots[(snapshot.entity_type, snapshot.entity_id)] = snapshot
        if self._realtime_publisher is not None:
            event = Event[ProgressSnapshot](
                type=f"{snapshot.entity_type}.progress",
                payload=snapshot,
                occurred_at=snapshot.updated_at,
            )
            await self._realtime_publisher(
                event,
                to=progress_room(snapshot.entity_type, snapshot.entity_id),
            )


__all__ = ["InMemoryProgressTracker"]
