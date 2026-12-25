"""Локальный вход API. Для запуска используйте ``uvicorn src.api:app``."""

from src.api import app

__all__ = ["app"]
