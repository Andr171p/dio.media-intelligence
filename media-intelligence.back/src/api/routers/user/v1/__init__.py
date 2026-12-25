from fastapi import APIRouter

from . import recordings

router = APIRouter(prefix="/v1")

router.include_router(recordings.router)

__all__ = ["router"]
