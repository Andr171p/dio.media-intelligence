from uuid import UUID

from temporalio.client import Client

from src.application.preparation import MediaJobSettledDTO

from .handlers import signal_media_job_settled


class TemporalPreparationCoordinator:
    def __init__(self, client: Client) -> None:
        self._client = client

    async def on_media_job_settled(
        self,
        preparation_id: UUID,
        event: MediaJobSettledDTO,
    ) -> None:
        await signal_media_job_settled(preparation_id, event, client=self._client)


__all__ = ["TemporalPreparationCoordinator"]
