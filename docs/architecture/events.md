# События, EventStore и доставка прогресса

В архитектуре MI чётко разведены четыре событийных механизма из `py-ddd-framework` (DDF). Каждый решает строго свою задачу и не перегружает соседние контуры.

| Механизм DDF | Что переносит | Гарантия и хранение |
|---|---|---|
| Внутренний `Event` + **`SqlAlchemyEventStore`** | Значимые бизнес-факты жизненного цикла агрегатов MI | В одной транзакции с агрегатом (`stored_events`), постоянный аудит |
| **`PublicEvent`** + **`SqlAlchemyOutboxStore`** | Межсервисные интеграционные события в RabbitMQ (`dios.events`) | At-least-once доставка после коммита (`persist=True`) |
| Входящий `ProcessingJobProgressed` из Media | Частые тики прогресса чанков и кадров (~1.5 сек) | Best-effort (`persist=False`), мимо БД и `EventStore` |
| **`ProgressSnapshot`** (`RedisCache`) + **`ddf.realtime`** | Актуальный процент/этап для UI и живой push в WebSocket | Горячий снимок с TTL в Redis + fan-out по комнатам `ConnectionManager` |

## 1. Аудит и история этапов в `SqlAlchemyEventStore`

В `stored_events` записываются только осмысленные переходы состояний (`RecordingPreparationStarted`, `TimelineRevisionPublished`, `SpeakerRevisionPublished`, `SubtitleTrackPublished`, `AnalysisStarted`, `AnalysisCompleted` и т.д.). Частые промежуточные тики прогресса (`кадр 14/30`, `кадр 15/30`) туда **не пишутся**, чтобы не раздувать таблицу аудита.

Для чтения истории изменений записи или запуска анализа (`GET /recordings/{id}/events`, `GET /analyses/{id}/events`) используется готовый метод `EventStore.find` из DDF с курсорной пагинацией по возрастанию UUIDv7:

```python
page = await event_store.find(
    CursorPagination(cursor=after, size=100),
    query=Condition(field="entityId", op="$eq", value=entity_id),
    sort=Sort(field="id", direction="asc"),
)
```

Сквозной `correlation_id` из контекста выполнения DDF сохраняется в индексированную колонку, позволяя отследить всю цепочку действий одного пользовательского запуска.

## 2. Межсервисная шина RabbitMQ (`dios.events`)

Все межсервисные события передаются в topic exchange `dios.events` в стандартном конверте `EventEnvelope` с routing key `{event_type}.v{version}`.

### Что MI читает из `dios.events` (`src/consumers`)

Входящие подписчики оформлены как отдельный асинхронный транспортный слой `src/consumers/` на `FastStream` (`RabbitRouter` + родной `EventEnvelope[PayloadDTO]` из DDF + `faststream.Depends` со своим пулом БД и FastStream `lifespan`, запуск через `src/bootstrap/broker.py`). `MediaEventsMiddleware` фильтрует `payload.namespace` до резолва зависимостей (чтобы события других сервисов платформы не открывали сессию БД) и пробрасывает `correlation_id` в контекст DDF:

- **Терминальные и стартовые события `dio.media.srv`:** `media.asset.ready|rejected|deleted`, `media.processing.job.started|succeeded|failed|cancelled` -> durable-подписчики вызывают команды `application/preparation`, обновляющие состояние `media_jobs`, и через порт `PreparationSignaler` идемпотентно отправляют **Temporal Signal** в ожидающий workflow подготовки.
- **События прогресса `dio.media.srv`:** `media.processing.job.progressed` -> эфемерный подписчик (`durable=False, auto_delete=True, AckPolicy.ACK_FIRST`) пересчитывает агрегированный прогресс записи в `ProgressTracker` без записи в PostgreSQL.

### Что MI публикует в `dios.events` (через `Outbox`)

Внутренние технические события MI остаются классом `Event` (`is_public=False`) и обрабатываются локальным outbox-relay (например, для старта Temporal workflows). Наружу уходят только `PublicEvent` (`is_public=True`):

- `mi.recording.ready` / `mi.recording.failed`;
- `mi.subtitles.ready`;
- `mi.analysis.completed` / `mi.analysis.partial` / `mi.analysis.failed`.

На эти события подписываются **DIOS Notification** (уведомление пользователя, закрывшего вкладку), мессенджер и будущие интеграции DIO Desk.

## 3. Конвейер живого прогресса (`ProgressTracker` -> `RedisCache` + `ddf.realtime`)

```mermaid
flowchart LR
    Src1["Консьюмер media.processing.job.progressed"]
    Src2["Temporal Activities MI (Timeline, Спикеры, Субтитры, Агент)"]
    PT["ProgressTracker"]
    Redis["RedisCache (ProgressSnapshot, TTL 24h)"]
    Pub["RealtimePublisher (RabbitMQ / Redis fan-out)"]
    CM["ConnectionManager (ddf.application.realtime)"]
    WS["WebSocket клиенты (ddf.api.ws)"]

    Src1 --> PT
    Src2 --> PT
    PT -->|"1. Сохранить снимок"| Redis
    PT -->|"2. Опубликовать событие"| Pub --> CM --> WS
```

Порядок «сначала обновить `ProgressSnapshot` в `RedisCache`, затем отправить событие в `RealtimePublisher`» гарантирует отсутствие гонок: клиент, открывший страницу в любую миллисекунду, всегда получит консистентное состояние через `GET` или при первичной подписке на комнату WebSocket.
