# События и прогресс

В MI несколько видов событий. У каждого своя задача.

| Механизм | Задача |
|---|---|
| Domain `Event` | Факт изменения агрегата |
| DDF EventStore | Аудит и чтение истории |
| Outbox | Надёжная доставка вовне и в workers |
| HTTP snapshot | Текущее состояние записи или анализа |
| SSE / polling | Доставка прогресса в UI |

EventStore даёт журнал фактов. Outbox доставляет интеграционные события. Снимок агрегата отвечает на вопрос о текущем состоянии. SSE переносит уже сохранённые этапы в браузер.

## Что даёт обновлённый EventStore

В DDF доступны запись и чтение:

```python
class EventStore(Protocol):
    async def record_all(self, events: Sequence[CollectedEvent]) -> None: ...

    async def get(self, event_id: UUID) -> StoredEvent | None: ...

    async def find(
        self,
        pagination: CursorPagination,
        query: QueryDTO | None = None,
        sort: Sort | None = None,
    ) -> Page[StoredEvent]: ...
```

Читается сохранённый факт `StoredEvent`, а не domain `Event`. `find` принимает только `CursorPagination`. Для журнала событий это уместно: offset плохо работает, пока в ленту продолжают писать новые записи.

Отдельные `list_by_entity`, `stream` и `subscribe` в DDF не нужны. Это частные случаи `find` и уже HTTP-слоя MI.

## Как читать ленту

Лента конкретного анализа:

```python
page = await event_store.find(
    CursorPagination(cursor=after, size=100),
    query=Condition(field="entityId", op="$eq", value=analysis_id),
    sort=Sort(field="id", direction="asc"),
)
```

Цепочка одного запроса читается тем же `find` по `correlationId`.

Фильтры ограничены whitelist: `eventType`, `entityId`, `entityType`, `correlationId`, `occurredOn`, `recordedAt`, `version`.

Поле курсора в pagination DDF называется `id`. У журнала это alias первичного ключа `event_id`. Если сортировку не передать, `paginate` читает `id DESC`. Для догона ленты порядок нужен возрастающий: `id ASC`.

Явная сортировка по `id` входит в контракт ленты. Pagination DDF при этом должна принимать alias `id` у `EventOrm`, а не только одноимённую колонку таблицы. Default-чтение без sort уже работает через synonym.

Для первой версии достаточно читать события run по `entityId`, если доменные события сразу пригодны для UI-ленты. HTTP всё равно отдаёт публичный progress DTO. Позже можно добавить отдельную проекцию прогресса; EventStore при этом останется аудитом.

## Индексы журнала

В `stored_events` заложены индексы под чтение:

- `(entity_type, entity_id, event_id)`
- `(correlation_id, event_id)` при непустом `correlation_id`
- `(entity_id, event_id)` при непустом `entity_id`
- `(event_type, event_id)`
- `(recorded_at, event_id)`

`event_id` остаётся первичным ключом. Отдельный индекс для `get` не нужен.

Для MI на старте особенно важны PK и индексы по сущности и correlation id. Остальные закрывают аудит по типу события и времени записи.

## Ограничение курсора

UUIDv7 удобен как sortable identifier и курсор UI-ленты. Это не строгая глобальная позиция стрима. Поэтому:

- после возврата на вкладку UI опирается на снимок агрегата;
- лента лишь догоняет события после курсора;
- checkpoint анализа хранится отдельно, в состоянии run и его шагов.

## Публикация наружу

Для связи с Media MI слушает брокер. Для UI достаточно EventStore и HTTP. Отдельный пользовательский inbox уведомлений можно добавить позже, когда появится сценарий «сообщить, даже если вкладка закрыта».
