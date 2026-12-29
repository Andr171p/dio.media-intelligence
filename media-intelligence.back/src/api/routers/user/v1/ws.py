from typing import Annotated

from collections.abc import Awaitable, Callable
from uuid import UUID

from ddf.api.ws import WsAdmission, create_ws_admitter, handle_subscription_commands, serve_websocket
from ddf.application.realtime import Connection, Event, Room, RoomResolver, Subscription
from ddf.application.realtime.exceptions import SubscriptionDeniedError
from fastapi import APIRouter, Depends, WebSocket
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.api.dependencies import db
from src.api.dependencies.auth import CurrentWsUser
from src.application.auth import AuthUser
from src.application.progress import ProgressSnapshot, progress_room, progress_tracker

from ._ws_room_access_rules import get_access_rule

PROGRESS_SUFFIX = ".progress"

type AccessVerifier = Callable[[AuthUser, str, UUID], Awaitable[bool]]

router = APIRouter(tags=["WebSocket"])


def _get_ws_subject_key(user: CurrentWsUser) -> str:
    return str(user.id)


admit_user_ws = create_ws_admitter(_get_ws_subject_key)
WsAdmissionDep = Annotated[WsAdmission, Depends(admit_user_ws)]


def _parse_entity_id(key: str) -> UUID:
    try:
        return UUID(key)
    except ValueError as exc:
        raise SubscriptionDeniedError("Invalid subscription resource identifier") from exc


def _parse_topic(topic: str) -> str:
    if not topic.endswith(PROGRESS_SUFFIX):
        raise SubscriptionDeniedError(f"Unsupported topic: {topic!r}")
    return topic.removesuffix(PROGRESS_SUFFIX)


def _create_default_verifier(session_factory: async_sessionmaker[AsyncSession]) -> AccessVerifier:

    async def verify(user: AuthUser, entity_type: str, entity_id: UUID) -> bool:
        if (rule := get_access_rule(entity_type)) is None:
            return False

        async with session_factory() as session:
            return await rule(session, user, entity_id)

    return verify


async def _offer_current_snapshot(connection: Connection, entity_type: str, entity_id: UUID) -> None:
    if (snapshot := await progress_tracker.get(entity_type, entity_id)) is None:
        return

    event = Event[ProgressSnapshot](
        type=f"{entity_type}.progress",
        payload=snapshot,
        occurred_at=snapshot.updated_at,
    )
    connection.offer(event.model_dump_json(by_alias=True, exclude_none=True))


def build_user_room_resolver(
    user: AuthUser,
    connection: Connection,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    verify_access: AccessVerifier | None = None,
) -> RoomResolver:
    verifier = verify_access or _create_default_verifier(session_factory)

    async def resolve_room(subscription: Subscription) -> Room:
        entity_id, entity_type = _parse_entity_id(subscription.key), _parse_topic(subscription.topic)

        if not await verifier(user, entity_type, entity_id):
            raise SubscriptionDeniedError("Access to requested resource denied")

        await _offer_current_snapshot(connection, entity_type, entity_id)
        return progress_room(entity_type, entity_id)

    return resolve_room


@router.websocket("/ws")
async def user_realtime_ws(
    websocket: WebSocket,
    user: CurrentWsUser,
    admission: WsAdmissionDep,
) -> None:
    verify_override = getattr(websocket.app.state, "ws_verify_access", None)

    async def handler(connection: Connection) -> None:
        resolve_room = build_user_room_resolver(
            user,
            connection,
            session_factory=db.sessionmaker,
            verify_access=verify_override,
        )
        await handle_subscription_commands(connection, resolve_room=resolve_room)

    await serve_websocket(websocket, handler, admission=admission)


__all__ = ["build_user_room_resolver", "router"]
