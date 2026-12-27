from src.bootstrap.env import load_backend_env

load_backend_env()

from .app import app  # noqa: E402

__all__ = ["app"]
