from typing import Any, Literal

import logging
from datetime import UTC, datetime
from uuid import UUID

from ddf.application.events import EventEnvelope
from ddf.domain.utils import apply_changes
from ddf.infra.brokers.rabbit import RabbitConfig
from faststream.rabbit import ExchangeType, RabbitBroker, RabbitExchange, RabbitQueue
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from temporalio.client import Client

from src.application.progress import build_media_progress_snapshot, progress_tracker
from src.infra.database.repositories import SqlAlchemyRecordingPreparationRepository
from src.infra.temporal.contracts import MediaJobSignal
from src.infra.temporal.handlers import signal_media_job_finished

logger = logging.getLogger(__name__)


class MediaJobProgressedPayload(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    job_id: UUID
    asset_id: UUID
    namespace: str
    operation: str
    phase: str
    completed: int | None = None
    total: int | None = None


class MediaJobLifecyclePayload(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    job_id: UUID
    asset_id: UUID
    namespace: str
    operation: str
    failure_code: str | None = None


def _patch_job_entry(
    media_jobs: tuple[dict[str, object], ...],
    job_id: UUID,
    **updates: object,
) -> tuple[dict[str, object], ...]:
    target = str(job_id)
    patched: list[dict[str, object]] = []
    for entry in media_jobs:
        item = dict(entry)
        if str(item.get("job_id")) == target:
            item.update({k: v for k, v in updates.items() if v is not None})
        patched.append(item)
    return tuple(patched)


class MediaEventsProcessor:
    """Обработчик событий ``dio.media.srv`` из шины ``dios.events``."""

    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        temporal_client: Client,
        *,
        namespace: str,
    ) -> None:
        self._sessionmaker = sessionmaker
        self._temporal_client = temporal_client
        self._namespace = namespace

    async def on_job_progressed(self, envelope: EventEnvelope[dict[str, Any]]) -> None:
        payload = MediaJobProgressedPayload.model_validate(envelope.payload)
        if payload.namespace != self._namespace:
            return

        async with self._sessionmaker() as session:
            repo = SqlAlchemyRecordingPreparationRepository(session)
            preparation = await repo.find_by_media_job_id(payload.job_id)

        if preparation is None or preparation.status.is_terminal:
            return

        jobs = tuple(dict(job) for job in preparation.media_jobs)
        updated_jobs = _patch_job_entry(
            jobs,
            payload.job_id,
            status="running",
            phase=payload.phase,
            completed=payload.completed,
            total=payload.total,
        )
        now = datetime.now(UTC)
        snapshot = build_media_progress_snapshot(
            preparation,
            now=now,
            media_jobs=updated_jobs,
            message=self._format_progress_message(payload),
        )
        await progress_tracker.publish(snapshot)

    async def on_job_started(self, envelope: EventEnvelope[dict[str, Any]]) -> None:
        payload = MediaJobLifecyclePayload.model_validate(envelope.payload)
        if payload.namespace != self._namespace:
            return

        now = datetime.now(UTC)
        async with self._sessionmaker() as session:
            repo = SqlAlchemyRecordingPreparationRepository(session)
            preparation = await repo.find_by_media_job_id(payload.job_id, for_update=True)
            if preparation is None or preparation.status.is_terminal:
                return

            jobs = tuple(dict(job) for job in preparation.media_jobs)
            updated_jobs = _patch_job_entry(jobs, payload.job_id, status="running")
            apply_changes(preparation, media_jobs=updated_jobs)
            await repo.update(preparation)
            await session.commit()

        snapshot = build_media_progress_snapshot(preparation, now=now)
        await progress_tracker.publish(snapshot)

    async def on_job_finished(
        self,
        envelope: EventEnvelope[dict[str, Any]],
        *,
        status: Literal["succeeded", "failed", "cancelled"],
    ) -> None:
        payload = MediaJobLifecyclePayload.model_validate(envelope.payload)
        if payload.namespace != self._namespace:
            return

        now = datetime.now(UTC)
        async with self._sessionmaker() as session:
            repo = SqlAlchemyRecordingPreparationRepository(session)
            preparation = await repo.find_by_media_job_id(payload.job_id, for_update=True)
            if preparation is None:
                return

            if not preparation.status.is_terminal:
                jobs = tuple(dict(job) for job in preparation.media_jobs)
                updated_jobs = _patch_job_entry(
                    jobs,
                    payload.job_id,
                    status=status,
                    failure_code=payload.failure_code,
                )
                apply_changes(preparation, media_jobs=updated_jobs)
                await repo.update(preparation)
                await session.commit()

        if not preparation.status.is_terminal:
            snapshot = build_media_progress_snapshot(preparation, now=now)
            await progress_tracker.publish(snapshot)

        await signal_media_job_finished(
            preparation.id,
            MediaJobSignal(
                job_id=payload.job_id,
                asset_id=payload.asset_id,
                operation=payload.operation,
                status=status,
                failure_code=payload.failure_code,
            ),
            client=self._temporal_client,
        )

    @staticmethod
    def _format_progress_message(payload: MediaJobProgressedPayload) -> str:
        op_title = {
            "transcribe": "Распознавание речи",
            "video_analysis": "Анализ ключевых кадров видео",
            "ocr": "Распознавание текста на экране",
            "vision": "Анализ визуальных сцен",
            "frame_extraction": "Извлечение кадров видео",
        }.get(payload.operation, f"Обработка ({payload.operation})")

        if payload.completed is not None and payload.total is not None and payload.total > 0:
            return f"{op_title} ({payload.completed} из {payload.total})"
        return op_title


def register_media_events_subscribers(
    broker: RabbitBroker,
    config: RabbitConfig,
    processor: MediaEventsProcessor,
) -> None:
    exchange = RabbitExchange(config.exchange, type=ExchangeType.TOPIC, durable=True)

    @broker.subscriber(
        RabbitQueue(
            "mi.media-jobs.progressed",
            durable=False,
            auto_delete=True,
            routing_key="media.processing.job.progressed.*",
        ),
        exchange,
    )
    async def _on_progressed(envelope: EventEnvelope[dict[str, Any]]) -> None:
        await processor.on_job_progressed(envelope)

    @broker.subscriber(
        RabbitQueue(
            "mi.media-jobs.started",
            durable=True,
            routing_key="media.processing.job.started.*",
        ),
        exchange,
    )
    async def _on_started(envelope: EventEnvelope[dict[str, Any]]) -> None:
        await processor.on_job_started(envelope)

    @broker.subscriber(
        RabbitQueue(
            "mi.media-jobs.succeeded",
            durable=True,
            routing_key="media.processing.job.succeeded.*",
        ),
        exchange,
    )
    async def _on_succeeded(envelope: EventEnvelope[dict[str, Any]]) -> None:
        await processor.on_job_finished(envelope, status="succeeded")

    @broker.subscriber(
        RabbitQueue(
            "mi.media-jobs.failed",
            durable=True,
            routing_key="media.processing.job.failed.*",
        ),
        exchange,
    )
    async def _on_failed(envelope: EventEnvelope[dict[str, Any]]) -> None:
        await processor.on_job_finished(envelope, status="failed")

    @broker.subscriber(
        RabbitQueue(
            "mi.media-jobs.cancelled",
            durable=True,
            routing_key="media.processing.job.cancelled.*",
        ),
        exchange,
    )
    async def _on_cancelled(envelope: EventEnvelope[dict[str, Any]]) -> None:
        await processor.on_job_finished(envelope, status="cancelled")


__all__ = [
    "MediaEventsProcessor",
    "MediaJobLifecyclePayload",
    "MediaJobProgressedPayload",
    "register_media_events_subscribers",
]
