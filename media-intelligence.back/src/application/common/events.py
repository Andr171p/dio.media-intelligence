from ddf.application.events import CollectedEvent, EventStore
from ddf.application.outbox import OutboxStore, save_events_to_outbox
from ddf.domain.models import AggregateRoot


async def persist_domain_events(*aggregates: AggregateRoot, event_store: EventStore, outbox: OutboxStore) -> None:
    """Фиксирует события агрегатов в журнале аудита и в outbox в рамках текущей транзакции."""

    for aggregate in aggregates:
        # noinspection PyProtectedMember
        if not aggregate._events:
            continue

        # noinspection PyProtectedMember
        collected: list[CollectedEvent] = [(event, aggregate) for event in aggregate._events]
        await event_store.record_all(collected)
        await save_events_to_outbox(outbox, aggregate)
