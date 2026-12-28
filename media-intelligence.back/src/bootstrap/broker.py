import asyncio

from src.bootstrap.observability import process_observability
from src.consumers import app

if __name__ == "__main__":
    with process_observability():
        asyncio.run(app.run())
