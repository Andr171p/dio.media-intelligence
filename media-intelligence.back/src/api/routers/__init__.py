from fastapi import APIRouter

from . import admin, service, user

router = APIRouter(prefix="/api")

router.include_router(user.router)
router.include_router(admin.router)
router.include_router(service.router)

__all__ = ["router"]
