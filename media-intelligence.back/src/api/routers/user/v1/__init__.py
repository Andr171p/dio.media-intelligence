from fastapi import APIRouter

from . import recordings, subtitles, timeline, ws

router = APIRouter(prefix="/v1")

router.include_router(recordings.router)
router.include_router(timeline.router)
router.include_router(subtitles.router)
router.include_router(ws.router)

__all__ = ["router"]
