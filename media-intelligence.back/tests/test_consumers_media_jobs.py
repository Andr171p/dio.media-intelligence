from typing import Any

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from ddf.application.context import get_context
from fast_depends import dependency_provider
from faststream.rabbit import TestRabbitBroker

from src.application.preparation import (
    MediaJobTerminalStatus,
    bind_preparation_signaler,
)
from src.application.progress import bind_progress_tracker
from src.consumers import broker
from src.consumers.dependencies import get_db, get_preparation_repository
from src.consumers.topology import DIOS_EVENTS_EXCHANGE
from src.domain.recordings import EffortTier, PreparationStage, PreparationStatus, RecordingPreparation
from src.infra.progress.in_memory import InMemoryProgressTracker


@dataclass
class FakeUoW:
    commits: int = 0
    rollbacks: int = 0

    async def __aenter__(self) -> FakeUoW:
        return self

    async def __aexit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        return None

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1

    async def flush(self) -> None:
        return None


@dataclass
class FakePreparationRepository:
    by_job_id: dict[UUID, RecordingPreparation] = field(default_factory=dict)
    updated: list[RecordingPreparation] = field(default_factory=list)

    async def find_by_media_job_id(
        self,
        job_id: UUID,
        *,
        for_update: bool = False,
    ) -> RecordingPreparation | None:
        _ = for_update
        return self.by_job_id.get(job_id)

    async def update(self, entity: RecordingPreparation) -> None:
        self.updated.append(entity)


@dataclass
class RecordedSignal:
    preparation_id: UUID
    job_id: UUID
    asset_id: UUID
    operation: str
    status: MediaJobTerminalStatus
    failure_code: str | None
    correlation_id: str | None


@dataclass
class FakePreparationSignaler:
    signals: list[RecordedSignal] = field(default_factory=list)

    async def notify_media_job_finished(
        self,
        preparation_id: UUID,
        *,
        job_id: UUID,
        asset_id: UUID,
        operation: str,
        status: MediaJobTerminalStatus,
        failure_code: str | None = None,
    ) -> None:
        self.signals.append(
            RecordedSignal(
                preparation_id=preparation_id,
                job_id=job_id,
                asset_id=asset_id,
                operation=operation,
                status=status,
                failure_code=failure_code,
                correlation_id=get_context().get("correlation_id"),
            ),
        )


def _envelope(event_type: str, payload: dict[str, Any], *, correlation_id: str = "corr-123") -> dict[str, Any]:
    return {
        "eventId": str(uuid4()),
        "eventType": event_type,
        "version": 1,
        "producer": "dio.media.srv",
        "occurredOn": datetime.now(UTC).isoformat(),
        "correlationId": correlation_id,
        "payload": payload,
    }


@pytest.mark.asyncio
async def test_media_jobs_consumers_flow_and_namespace_short_circuit() -> None:
    now = datetime.now(UTC)
    recording_id = uuid4()
    job_id = uuid4()
    asset_id = uuid4()

    preparation = RecordingPreparation(
        recording_id=recording_id,
        organization_id=uuid4(),
        effort=EffortTier.BALANCED,
        status=PreparationStatus.RUNNING,
        stage=PreparationStage.PROCESSING_MEDIA,
        media_jobs=(
            {
                "job_id": str(job_id),
                "asset_id": str(asset_id),
                "operation": "video_analysis",
                "status": "pending",
            },
        ),
        created_at=now,
        updated_at=now,
    )

    repo = FakePreparationRepository(by_job_id={job_id: preparation})
    uow = FakeUoW()
    db_open_count = 0

    async def fake_get_db() -> AsyncIterator[FakeUoW]:
        nonlocal db_open_count
        db_open_count += 1
        yield uow

    async def fake_get_repo() -> FakePreparationRepository:
        return repo

    tracker = InMemoryProgressTracker()
    signaler = FakePreparationSignaler()
    bind_progress_tracker(tracker)
    bind_preparation_signaler(signaler)

    with (
        dependency_provider.scope(get_db, fake_get_db),
        dependency_provider.scope(get_preparation_repository, fake_get_repo),
    ):
        async with TestRabbitBroker(broker) as test_broker:
            # 1. Чужой namespace отсекается в MediaEventsMiddleware ДО открытия сессии БД
            await test_broker.publish(
                _envelope(
                    "media.processing.job.started",
                    {
                        "jobId": str(job_id),
                        "assetId": str(asset_id),
                        "namespace": "foreign-service",
                        "operation": "video_analysis",
                    },
                ),
                exchange=DIOS_EVENTS_EXCHANGE,
                routing_key="media.processing.job.started.v1",
            )
            assert db_open_count == 0
            assert uow.commits == 0

            # 2. Эфемерный прогресс обновляет ProgressTracker без коммита в БД
            await test_broker.publish(
                _envelope(
                    "media.processing.job.progressed",
                    {
                        "jobId": str(job_id),
                        "assetId": str(asset_id),
                        "namespace": "media-intelligence",
                        "operation": "video_analysis",
                        "phase": "ocr",
                        "completed": 10,
                        "total": 20,
                    },
                ),
                exchange=DIOS_EVENTS_EXCHANGE,
                routing_key="media.processing.job.progressed.v1",
            )
            snapshot = await tracker.get("recording", recording_id)
            assert snapshot is not None
            assert snapshot.percent == 37
            assert "10 из 20" in snapshot.message
            assert uow.commits == 0

            # 3. Терминальное событие обновляет агрегат, коммитит UoW и шлёт сигнал с correlation_id
            await test_broker.publish(
                _envelope(
                    "media.processing.job.succeeded",
                    {
                        "jobId": str(job_id),
                        "assetId": str(asset_id),
                        "namespace": "media-intelligence",
                        "operation": "video_analysis",
                    },
                    correlation_id="trace-xyz",
                ),
                exchange=DIOS_EVENTS_EXCHANGE,
                routing_key="media.processing.job.succeeded.v1",
            )

    assert uow.commits == 1
    assert preparation.media_jobs[0]["status"] == "succeeded"
    final_snapshot = await tracker.get("recording", recording_id)
    assert final_snapshot is not None
    assert final_snapshot.percent == 70
    assert len(signaler.signals) == 1
    assert signaler.signals[0].preparation_id == preparation.id
    assert signaler.signals[0].status == "succeeded"
    assert signaler.signals[0].correlation_id == "trace-xyz"
