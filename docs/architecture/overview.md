# Обзор архитектуры

**Media Intelligence (MI)** — самостоятельный сервис экосистемы DIOS. Он управляет логическими записями, собирает нормализованный `Timeline`, идентифицирует участников встречи, формирует субтитры с переводом и выполняет доказательный AI-анализ по настраиваемым шаблонам.

Хранение файлов и тяжёлая медиа-обработка (транскрибация, диаризация, VAD, OCR, Vision, декодирование видео и извлечение кадров) полностью делегированы **Media Service** (`dio.media.srv`). MI никогда не проксирует медиабайты через свой API.

## Контекст в экосистеме

```mermaid
flowchart LR
    User["Пользователь"]
    UI["MI Web UI"]
    MI["Media Intelligence"]
    Media["dio.media.srv"]
    IAM["DIOS IAM / DIO Desk"]
    Rabbit["RabbitMQ (dios.events)"]
    Redis["Redis (Cache, Leases, Realtime)"]

    User --> UI
    UI -->|"REST + WebSocket (ddf.api.ws)"| MI
    UI -->|"Прямая загрузка и скачивание по grant"| Media
    MI -->|"Processing jobs, артефакты, frame_extraction"| Media
    IAM -->|"SSO и справочник сотрудников"| MI
    Media -->|"PublicEvent + прогресс jobs"| Rabbit
    Rabbit -->|"События Media и PublicEvent MI"| MI
    MI <-->|"ProgressSnapshot, ConcurrencyLimiter"| Redis
```

## Ядро наблюдений и подключаемые модули

Архитектура разделена на **неизменяемое ядро фактов записи** и **независимые производные модули**. Это позволяет развивать сервис и добавлять новые возможности (субтитры, переводы, оглавление, экспорт в базу знаний, предложения задач) без переделки базовых сущностей.

```mermaid
flowchart TD
    Rec["Recording + RecordingSources"]
    TL["TimelineRevision (Речь, визуальные наблюдения, пропуски)"]
    Ev["Unified Evidence (Цитаты, кадры, OCR-регионы, медиа-интервалы)"]
    Agent["Shared AgentRuntime (LlmClient, ToolRegistry, AliasRegistry)"]

    Part["Participants & Speakers (Состав, UserLink, Кластеры, TalkStats)"]
    Sub["Subtitles & Translation (Оригинальные cues, VTT/SRT, Переводы)"]
    Ana["Analysis Runs (AnalysisProfileVersion, Findings)"]

    Rec --> TL
    TL --> Part
    TL --> Sub
    TL --> Ana
    Part -->|"Динамические имена спикеров"| Sub
    Part -->|"SpeakerRevision"| Ana
    Agent --> Part
    Agent --> Ana
    Part -->|"Доказательства идентификации"| Ev
    Ana -->|"Доказательства выводов"| Ev
```

### Главные объекты системы

| Объект | Назначение |
|---|---|
| **`Recording`** | Логическая запись пользователя (один файл или несколько частей одной встречи), её контекст и выбранный режим глубины (`effort`) |
| **`TimelineRevision`** | Неизменяемый нормализованный снимок того, что происходило на записи во времени (речь, кадры с OCR/Vision, пропуски) |
| **`SpeakerRevision`** | Состав присутствовавших и упомянутых лиц (`Participant`), привязки к пользователям системы (`UserLink`), склеенные голосовые дорожки (`SpeakerCluster`) и статистика времени речи (`TalkStats`) |
| **`SubtitleTrack`** | Дорожка коротких синхронизированных субтитров (`SubtitleCue`) на языке оригинала или перевод на выбранный язык |
| **`Evidence`** | Единый проверяемый источник (точная цитата, извлечённый кадр, область OCR, диапазон записи), общий для карточек спикеров и выводов анализа |
| **`AnalysisProfile`** | Версионируемый декларативный шаблон анализа (цель, структура разделов, правила доказательств, минимальные требования к подготовке) |
| **`AnalysisRun`** | Конкретный запуск анализа по `1..N` записям с зафиксированными входными ревизиями, пошаговыми checkpoints и итоговыми `Finding` |

## Границы ответственности

**В зоне MI**

- карточки записей, пакетный запуск обработки `N` записей и контроль прав доступа;
- выбор параметров подготовки по режиму глубины (`fast` / `balanced` / `deep`) и профилю анализа;
- нормализованный `Timeline` (без ручного редактирования текста транскрипта — доменные термины передаются через контекст/глоссарий);
- гибридное разрешение спикеров (детерминированная склейка чанков + мультимодальный AI-агент + привязка к пользователям DIOS + расчёт `TalkStats` + быстрая правка в 1 клик);
- автоматическая нарезка оригинальных субтитров, их оконный LLM-перевод и отдача `.vtt` / `.srt` / JSON;
- профили анализа, общий `AgentRuntime`, верификация алиасов и материализация `Evidence`;
- сквозной живой прогресс на всех этапах (`ProgressSnapshot` + WebSocket из DDF), кэширование анализов, квоты, отмена и `resume`.

**В зоне `dio.media.srv`**

- multipart-загрузка в S3, антивирусная проверка и выдача временных ссылок (`download grant`);
- `transcribe` и `video_analysis` (VAD-чанкинг, расчёт пересечения спикеров в нахлёсте чанков `speaker_overlaps`, отбор ключевых кадров, OCR, Vision);
- операция точечного извлечения кадров по таймкодам `frame_extraction` (с политикой `hold_last` на длинных GOP демонстрации экрана);
- публикация lifecycle-событий и throttled-событий прогресса в RabbitMQ (`dios.events`).

## Слои приложения

Сервис построен на `py-ddd-framework` (DDF) и следует тем же архитектурным конвенциям, что и `dio.media.srv`:

| Слой | Ответственность |
|---|---|
| `domain` | Чистые `dataclass`-агрегаты и сущности, статусы, переходы состояний и бизнес-инварианты. Развивающиеся структуры хранятся как `Mapping` |
| `application` | Use cases, планировщики подготовки и анализа, `AgentRuntime`, инструменты агента, `SubtitleSegmenter`, `ProgressTracker`, строгие Pydantic-контракты и проверка JSON Schema |
| `infra` | PostgreSQL (SQLAlchemy, `EventStore`, `Outbox`), Temporal workflows/activities, RabbitMQ consumer/publisher, Redis (`Cache`, `ConcurrencyLimiter`, `RateLimiter`, `Realtime`), клиенты Media и IAM, адаптер `LlmClient` |
| `api` | FastAPI роутеры (`user`, `admin`, `service`) и мультиплексированный WebSocket-шлюз прогресса на базе `ddf.api.ws` |
