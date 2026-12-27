"""Клиент Temporal и стартер workflow подготовки для HTTP API."""

import logging

from temporalio.client import Client

from src.application.preparation.exceptions import PreparationTemporalUnavailableError
from src.application.preparation.starter import PreparationWorkflowStarter
from src.infra.temporal.client import connect
from src.infra.temporal.config import TemporalConfig
from src.infra.temporal.starter import TemporalPreparationWorkflowStarter

logger = logging.getLogger(__name__)

temporal_config = TemporalConfig()


class _TemporalState:
    client: Client | None = None
    starter: PreparationWorkflowStarter | None = None


_state = _TemporalState()


async def connect_temporal() -> None:
    """Подключает Temporal при старте API. Ошибка не должна ронять GET-ручки."""

    try:
        _state.client = await connect(temporal_config)
        _state.starter = TemporalPreparationWorkflowStarter(_state.client)
    except Exception:
        logger.exception("Temporal is unavailable; GET remains available, POST preparations will fail.")
        _state.client = None
        _state.starter = None


async def close_temporal() -> None:
    _state.client = None
    _state.starter = None


async def get_preparation_starter() -> PreparationWorkflowStarter:
    if _state.starter is None:
        await connect_temporal()
    if _state.starter is None:
        raise PreparationTemporalUnavailableError()
    return _state.starter


__all__ = [
    "close_temporal",
    "connect_temporal",
    "get_preparation_starter",
    "temporal_config",
]
