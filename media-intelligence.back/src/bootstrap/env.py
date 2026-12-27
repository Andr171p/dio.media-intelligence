"""Загрузка локального ``.env`` бэкенда до чтения конфигурации процесса."""

from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def load_backend_env() -> None:
    """Подхватывает ``media-intelligence.back/.env``, не перезаписывая уже заданные переменные."""

    load_dotenv(BACKEND_ROOT / ".env")


__all__ = ["BACKEND_ROOT", "load_backend_env"]
