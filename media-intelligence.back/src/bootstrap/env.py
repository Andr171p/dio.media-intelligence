from pathlib import Path

from dotenv import load_dotenv

_loaded = False


def load_backend_env() -> None:
    global _loaded
    if _loaded:
        return

    backend_root = Path(__file__).resolve().parents[2]
    repo_root = backend_root.parent

    load_dotenv(backend_root / ".env", override=False)
    load_dotenv(repo_root / ".env", override=False)
    _loaded = True


__all__ = ["load_backend_env"]
