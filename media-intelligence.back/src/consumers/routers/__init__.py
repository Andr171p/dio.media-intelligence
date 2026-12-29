from faststream.rabbit import RabbitRouter

from . import media_jobs

router = RabbitRouter()

router.include_router(media_jobs.router)

__all__ = ["router"]
