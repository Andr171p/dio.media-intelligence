# Стек

Стек MI продолжает решения Media Service и DDF. Новые технологии добавляются только там, где появляется отдельная ответственность.

## Основные технологии

| Слой | Выбор | Зачем |
|---|---|---|
| Каркас сервиса | DDF | Агрегаты, EventStore, outbox, репозитории, observability |
| HTTP API | FastAPI | Контракт UI, SSE прогресса и admin API |
| Язык | Python 3.14 | Как в текущем каркасе бэкенда |
| Оркестрация | Temporal | Подготовка, импорт, анализ, Agent Loop |
| Основная БД | PostgreSQL + JSONB | Записи, Timeline, профили, findings |
| Файлы и обработка | Media Service + S3 | Байты, jobs, артефакты, кадры |
| События сервисов | Outbox DDF + брокер | Media → MI без polling как основного механизма |
| Журнал и лента UI | DDF EventStore `get` / `find` | Аудит, догон SSE и polling |
| Контракты application | Pydantic | API, профили, tool-аргументы |
| Проверка результата | JSON Schema, `jsonschema` | Динамический результат профиля |
| Модели | `LlmClient` и OpenAI-compatible адаптер | Роли, structured output, финальная проверка в MI |
| Агент | Свой bounded loop внутри Temporal | Контроль бюджета и checkpoint |
| Наблюдаемость | OpenTelemetry, LLM traces | Технические и агентские трассы |
| Кэш и лимиты частоты | Redis, механизмы DDF | Сессии, rate limit, короткоживущие данные |
| Аутентификация | DIOS token / DIO Desk IAM | Как в Media, с последующим переносом |

## Что сознательно не берём на старте

- MongoDB, ClickHouse и отдельная time-series БД ради Timeline.
- Elasticsearch, пока PostgreSQL закрывает поиск по расшифровке.
- LangChain или LangGraph как каркас движка.
- MCP внутри собственного сервиса.
- Отдельный микросервис на каждый модуль анализа.
- WebSocket как обязательный канал прогресса.
- Отдельная админка моделей на старте.

Pydantic AI можно рассмотреть позже как адаптер tool calling, если собственный цикл станет дорогим в сопровождении. Оркестрация, бюджет и состояние при этом остаются в MI и Temporal.

## Структура кода

```text
src/
  domain/
    recordings/
    timeline/
    speakers/
    profiles/
    analysis/
    evidence/
    findings/
  application/
    recordings/
    timeline/
    speakers/
    preparation/
    profiles/
    analysis/
    investigation/
    evidence/
    inference/
    llm/
  infra/
    persistence/
    media/
    temporal/
    providers/
    brokers/
  api/
```

Доменные модели — dataclass. Команды и DTO — application. Инфраструктура реализует протоколы хранения и внешних клиентов.

## Данные агента

| Данные | Где живут |
|---|---|
| AnalysisRun, findings, evidence | PostgreSQL |
| Ходы агента, tool calls, usage, checkpoint | PostgreSQL |
| Журнал доменных событий | PostgreSQL, `stored_events` |
| Большие промежуточные результаты | Object Storage |
| Временные кадры | Media |
| Состояние workflow | Temporal |

Через Temporal не передаются полные расшифровки и изображения.
