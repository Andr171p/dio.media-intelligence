import asyncio

from src.bootstrap.env import load_backend_env
from src.bootstrap.observability import process_observability

load_backend_env()

from src.infra.outbox.relay import run_outbox_relay  # noqa: E402

if __name__ == "__main__":
    with process_observability():
        asyncio.run(run_outbox_relay())
