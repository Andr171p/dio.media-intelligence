from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


@lru_cache(maxsize=1)
def load_backend_env() -> None:
    backend_root = Path(__file__).resolve().parents[2]
    repo_root = backend_root.parent

    load_dotenv(backend_root / ".env", override=False)
    load_dotenv(repo_root / ".env", override=False)


__all__ = ["load_backend_env"]
