from ddf.infra.brokers.rabbit import RabbitConfig
from faststream.rabbit import ExchangeType, RabbitExchange, RabbitQueue

rabbit_config = RabbitConfig()

DIOS_EVENTS_EXCHANGE = RabbitExchange(
    rabbit_config.exchange,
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
    "rabbit_config",
]
