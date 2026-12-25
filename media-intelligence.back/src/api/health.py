from ddf.api.health import HealthCheck, HealthState, create_health_router
from sqlalchemy import text

from src.api.dependencies import db


async def check_database() -> None:
    async with db.engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


health_state = HealthState()
health_checks = (HealthCheck("postgres", check_database),)

router = create_health_router(health_checks, health_state)

__all__ = ["health_state", "router"]
