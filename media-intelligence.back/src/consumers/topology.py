import os

from faststream.rabbit import ExchangeType, RabbitExchange, RabbitQueue

from src.bootstrap.env import load_backend_env

load_backend_env()

DIOS_EVENTS_EXCHANGE = RabbitExchange(
    os.getenv("RABBIT_EXCHANGE", "dios.events"),
    type=ExchangeType.TOPIC,
    durable=True,
)

MEDIA_JOB_PROGRESSED_QUEUE = RabbitQueue(
    "mi.media-jobs.progressed",
    durable=False,
    auto_delete=True,
    routing_key="media.processing.job.progressed.*",
)

MEDIA_JOB_STARTED_QUEUE = RabbitQueue(
    "mi.media-jobs.started",
    durable=True,
    routing_key="media.processing.job.started.*",
)

MEDIA_JOB_SUCCEEDED_QUEUE = RabbitQueue(
    "mi.media-jobs.succeeded",
    durable=True,
    routing_key="media.processing.job.succeeded.*",
)

MEDIA_JOB_FAILED_QUEUE = RabbitQueue(
    "mi.media-jobs.failed",
    durable=True,
    routing_key="media.processing.job.failed.*",
)

MEDIA_JOB_CANCELLED_QUEUE = RabbitQueue(
    "mi.media-jobs.cancelled",
    durable=True,
    routing_key="media.processing.job.cancelled.*",
)

__all__ = [
    "DIOS_EVENTS_EXCHANGE",
    "MEDIA_JOB_CANCELLED_QUEUE",
    "MEDIA_JOB_FAILED_QUEUE",
    "MEDIA_JOB_PROGRESSED_QUEUE",
    "MEDIA_JOB_STARTED_QUEUE",
    "MEDIA_JOB_SUCCEEDED_QUEUE",
]
