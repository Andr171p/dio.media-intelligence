from pathlib import Path

from dotenv import load_dotenv

_backend_root = Path(__file__).resolve().parent.parent
_repo_root = _backend_root.parent

load_dotenv(_backend_root / ".env", override=False)
load_dotenv(_repo_root / ".env", override=False)
