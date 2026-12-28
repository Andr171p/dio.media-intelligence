from fastapi import APIRouter

from . import recordings, ws

router = APIRouter(prefix="/v1")

router.include_router(recordings.router)
router.include_router(ws.router)

__all__ = ["router"]
