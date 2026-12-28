from uuid import UUID

from temporalio.client import Client

from src.application.preparation import MediaJobTerminalStatus

from .contracts import MediaJobSignal
from .handlers import signal_media_job_finished


class TemporalPreparationSignaler:
    def __init__(self, client: Client) -> None:
        self._client = client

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
        await signal_media_job_finished(
            preparation_id,
            MediaJobSignal(
                job_id=job_id,
                asset_id=asset_id,
                operation=operation,
                status=status,
                failure_code=failure_code,
            ),
            client=self._client,
        )


__all__ = ["TemporalPreparationSignaler"]
