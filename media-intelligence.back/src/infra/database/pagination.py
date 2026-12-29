"""Хронологическая keyset-пагинация по паре ``(int_column, id)`` поверх SQLAlchemy.

Временный адаптер до добавления поддержки целочисленных cursor-полей в ``ddf.infra.database.sqlalchemy.utils.paginate``.
Для определения ``has_next`` запрашивает ``size + 1`` строк и формирует компактный URL-safe Base64 курсор,
используя ``UUIDv7`` первичный ключ как детерминированный tie-breaker при совпадающих значениях ``int_column``.
"""

import base64
import binascii
from collections.abc import Callable
from uuid import UUID

import orjson
from ddf.application.dtos import CursorPagination, Page, create_page
from ddf.infra.database.sqlalchemy import Base
from sqlalchemy import ColumnElement, Select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from src.application.timeline.exceptions import InvalidTimelineCursorError


def encode_int_cursor(sort_value: int, row_id: UUID) -> str:
    raw = orjson.dumps({"v": sort_value, "i": str(row_id)})
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def decode_int_cursor(cursor: str) -> tuple[int, UUID]:
    try:
        padding = "=" * (-len(cursor) % 4)
        raw = base64.b64decode((cursor + padding).encode("ascii"), altchars=b"-_", validate=True)
        data = orjson.loads(raw)
        value = data["v"]
        row_id = UUID(str(data["i"]))
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError("Cursor value must be an integer")
        return value, row_id
    except (binascii.Error, KeyError, TypeError, ValueError, orjson.JSONDecodeError) as exc:
        raise InvalidTimelineCursorError("Invalid pagination cursor.") from exc


async def paginate_by_int_cursor[ModelT: Base, ItemT](
    session: AsyncSession,
    stmt: Select[tuple[ModelT]],
    pagination: CursorPagination,
    *,
    sort_column: InstrumentedAttribute[int],
    id_column: InstrumentedAttribute[UUID],
    from_model: Callable[[ModelT], ItemT],
) -> Page[ItemT]:
    if pagination.cursor is not None:
        cursor_val, cursor_id = decode_int_cursor(pagination.cursor)
        predicate: ColumnElement[bool] = or_(
            sort_column > cursor_val,
            and_(sort_column == cursor_val, id_column > cursor_id),
        )
        stmt = stmt.where(predicate)

    ordered = stmt.order_by(sort_column.asc(), id_column.asc()).limit(pagination.size + 1)
    models = list((await session.scalars(ordered)).all())
    has_next = len(models) > pagination.size
    page_models = models[: pagination.size]

    next_cursor: str | None = None
    if has_next and page_models:
        last = page_models[-1]
        next_cursor = encode_int_cursor(getattr(last, sort_column.key), getattr(last, id_column.key))

    items = [from_model(model) for model in page_models]
    return create_page(pagination, items, next_cursor=next_cursor, has_next=has_next)


__all__ = ["decode_int_cursor", "encode_int_cursor", "paginate_by_int_cursor"]
