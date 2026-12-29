# Технологический стек и переиспользование DDF

Стек MI унифицирован с `dio.media.srv` и максимально опирается на готовые инфраструктурные модули `py-ddd-framework` (DDF), не изобретая собственные велосипеды для транспорта, очередей, кэша и лимитеров.

## Основные технологии

| Слой | Технология | Роль в сервисе |
|---|---|---|
| Язык и runtime | Python 3.14, asyncio | Единый стандарт бэкенда экосистемы |
| Прикладной каркас | `py-ddd-framework` (DDF) | Доменные базовые классы, репозитории, `EventStore`, `Outbox`, `Realtime/WS`, лимитеры, кэш, OTel |
| HTTP и WebSocket API | FastAPI + `ddf.api.ws` | REST API и мультиплексированный WebSocket живого прогресса |
| Долгоживущая оркестрация | Temporal | `RecordingPreparationWorkflow`, `SubtitleTranslationWorkflow`, `AnalysisWorkflow`, пошаговый `AgentRuntime` |
| Основное хранилище | PostgreSQL + SQLAlchemy 2 | Записи, `TimelineRevision`, спикеры, субтитры, `Evidence`, профили, `AnalysisRun`, `EventStore`, `Outbox` |
| Межсервисный брокер | RabbitMQ + FastStream | Шина `dios.events` (события и прогресс от `dio.media.srv`, публичные события MI) |
| Оперативное состояние и квоты | Redis | `ProgressSnapshot`, `ConcurrencyLimiter` (TTL leases), `RedisRateLimiter`, кэш справочников, realtime fan-out |
| Медиа и ML-пайплайны | `dio.media.srv` + S3 | Хранение файлов, STT, VAD, `speaker_overlaps`, OCR, Vision, `frame_extraction` |
| Вызов LLM | Свой порт `LlmClient` + `AsyncOpenAI` | Ролевая маршрутизация моделей в MI (AI Tunnel, Yandex Cloud, будущий LiteLLM Proxy) |
| Потоковый парсинг | `ijson` + инкрементальный JSONL | Импорт больших `transcript.json` и `timeline.jsonl` без всплесков памяти |
| Валидация контрактов | Pydantic v2 + `jsonschema` | DTO, DSL профилей анализа и проверка динамических `Finding` |
| Наблюдаемость | OpenTelemetry + `structlog` (DDF) | Сквозные распределённые трассы, метрики WS/Outbox/лимитеров и учёт токенов |

## Карта переиспользования модулей `py-ddd-framework`

- **`ddf.domain`** — `AggregateRoot`, `Entity`, `Event`, `PublicEvent` (строгая валидация формата `<context>.<entity>.<fact>`), генерация сортируемых `UUIDv7`.
- **`ddf.application.realtime` + `ddf.infra.realtime.{rabbit,redis}` + `ddf.api.ws`** — полный стек WebSocket-доставки прогресса: `ConnectionManager`, комнаты `Room`, протокол `subscription.subscribe` / `unsubscribe` с `RoomResolver`, `create_ws_admitter` и межпроцессный fan-out.
- **`ddf.application.events` + `ddf.infra.events.sqlalchemy`** — `EventEnvelope`, `SqlAlchemyEventStore` (`record_all`, `get`, `find` с `CursorPagination`).
- **`ddf.application.outbox` + `ddf.infra.outbox.sqlalchemy`** — `SqlAlchemyOutboxStore`, `OutboxProcessor` (`FOR UPDATE SKIP LOCKED`) и мгновенное пробуждение через `PostgresOutboxListener` (`LISTEN/NOTIFY`).
- **`ddf.infra.brokers.rabbit`** — `RabbitConfig` и `create_rabbit_publisher` с разделением `persist=True` (для Outbox) и `persist=False` (для эфемерных уведомлений).
- **`ddf.application.limits` + `ddf.infra.limits.concurrency.redis`** — `ConcurrencyLimiter` и `ConcurrencyLease` на Lua-скриптах Redis для ограничения параллельных тяжёлых подготовок и анализов.
- **`ddf.ratelimit.redis` + `ddf.ratelimit.fastapi`** — `RedisRateLimiter` (token bucket / sliding window) для защиты API и WS.
- **`ddf.infra.cache`** — `RedisCache`, `InMemoryCache`, `MultiLevelCache` и `CachedRepository` (`OrJsonSerializer` / `MsgpackSerializer`) для снимков прогресса, версий профилей и карточек пользователей IAM.
- **`ddf.application.dsl` + `ddf.infra.database.sqlalchemy`** — `DataMapper`, `SqlAlchemyRepository`, оптимистичные блокировки (`version`), фильтрация и пагинация списков.
- **`ddf.api.health` + `ddf.api.logging` + `ddf.infra.observability`** — readiness/liveness проверки, контекстный `correlation_id` и автоинструментация FastAPI.

*(Примечание: вызов языковых моделей и ролевой роутинг реализуются непосредственно в MI в `src/application/agent` и `src/infra/llm`, так как в DDF нет AI-модуля).*

## Что сознательно не усложняем на старте

- Не вводим Elasticsearch, ClickHouse или отдельную векторную БД — для временных окон и полнотекстового поиска внутри записи возможностей PostgreSQL достаточно.
- Не тащим тяжёлые агентские фреймворки (LangChain / LangGraph) — собственный компактный `AgentRuntime` поверх Temporal проще контролировать по бюджету, идемпотентности шагов и материализации `Evidence`.
- Не дробим MI на микросервисы для спикеров, субтитров и анализа — это модули одного монолитного кодового ядра с разными Temporal workflows и общими таблицами `Timeline` и `Evidence`.

## Структура пакетов `media-intelligence.back/src`

```text
src/
  domain/
    recordings/      # Recording, RecordingSource, EffortTier
    timeline/        # TimelineRevision, TimelineRevisionSource, TimelineItem
    evidence/        # Evidence, EvidenceKind
    participants/    # SpeakerRevision, Participant, UserLink, SpeakerCluster, TalkStats
    subtitles/       # SubtitleTrack, SubtitleCue
    profiles/        # AnalysisProfile, AnalysisProfileVersion
    analysis/        # AnalysisRun, AnalysisInput
    findings/        # Finding, FindingEvidence
  application/
    agentic/         # LlmClient порт, AgentRuntime, ToolRegistry, AliasRegistry, EvidenceMaterializer
    recordings/      # CRUD, builders и доступ к карточкам записей
    preparation/     # PreparationPlanner, RecordingPreparation, реакция на события Media, PreparationSignaler
    timeline/        # Потоковый импорт артефактов и чтение окон со спикерами
    participants/    # Склейка speaker_overlaps, SpeakerResolutionAgent, TalkStats, ручные правки
    subtitles/       # SubtitleSegmenter (0 токенов), перевод субтитров, экспорт VTT/SRT/JSON
    profiles/        # DSL конфигурации и ProfileCompiler
    analysis/        # ExecutionPlanner, разбор окон, исследование и валидация результатов
    submissions/     # Пакетный запуск: N записей + переводы субтитров + K анализов
    progress/        # ProgressTracker порт (LocalProxy) и расчёт снимков ProgressSnapshot
    directory/       # Порт OrganizationUserDirectory для поиска сотрудников в IAM/Desk
  infra/
    database/        # SQLAlchemy ORM, DataMappers, репозитории, create_database, EventStore, Outbox
    brokers/         # Исходящий RabbitMQ publisher в шину dios.events
    progress/        # Реализации ProgressTracker (redis/, in_memory/)
    redis/           # Конфигурация и клиент Redis
    outbox/          # Outbox relay на LISTEN/NOTIFY PostgreSQL
    llm/             # OpenAI-compatible адаптер LlmClient и учёт вызовов
    services/        # HTTP-клиенты dio.media.srv (включая frame_extraction) и DIOS IAM
    temporal/        # Workflows, activities, handlers, dependencies (WorkerRuntime) и TemporalPreparationSignaler
  api/
    app.py           # FastAPI приложение и create_app
    lifespan.py      # Жизненный цикл HTTP/WS ресурсов
    dependencies/    # FastAPI DI (свой пул db.py, auth.py, media.py, репозитории)
    routers/         # HTTP и WebSocket (ddf.api.ws) маршруты user/v1, admin/v1, service/v1
  consumers/
    app.py           # Модульные broker / app, create_rabbit_broker и create_faststream_app
    lifespan.py      # FastStream lifespan консьюмера (БД, Redis, Temporal signaler)
    dependencies/    # FastStream DI (свой пул db.py и репозитории на faststream.Depends)
    middlewares.py   # MediaEventsMiddleware: отсев чужих namespace и проброс correlation_id
    topology.py      # Декларации RabbitExchange и RabbitQueue
    routers/         # Плоские декларативные подписчики @router.subscriber(...) на EventEnvelope[DTO]
  bootstrap/         # Точки входа процессов: outbox.py, broker.py, workers/ (__main__.py)
```
