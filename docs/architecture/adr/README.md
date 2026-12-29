# Архитектурные решения (ADR)

ADR фиксируют ключевые решения, определяющие границы сервиса, модель данных и интеграции. Подробное устройство модулей раскрыто в основных документах раздела [Архитектура](../README.md).

| Номер | Решение | Статус |
|---|---|---|
| [0001](0001-timeline-in-mi.md) | Timeline хранится в MI как неизменяемая рабочая проекция | Принято |
| [0002](0002-recording-and-analysis-independence.md) | `Recording` и `AnalysisRun` независимы, пакетный запуск работает через фасад `Submission` | Принято |
| [0003](0003-evidence-module.md) | Единый модуль `Evidence` для спикеров и анализов, модели работают только с алиасами | Принято |
| [0004](0004-configurable-analysis-profiles.md) | Профиль анализа — версионируемые декларативные данные | Принято |
| [0005](0005-domain-mapping-fields.md) | Гибкие структуры в домене хранятся как `Mapping` | Принято |
| [0006](0006-temporal-and-agent-loop.md) | Temporal оркестрирует подготовку, перевод субтитров и общий `AgentRuntime` | Принято |
| [0007](0007-media-frames-and-events.md) | Извлечение кадров (`frame_extraction`), lifecycle и прогресс приходят из Media через `dios.events` | Принято |
| [0008](0008-preparation-profiles-and-quotas.md) | Единые режимы глубины (`fast` / `balanced` / `deep`), квоты и `ConcurrencyLimiter` из DDF | Принято |
| [0009](0009-analysis-cache.md) | Повторный анализ того же снимка входных ревизий отдаётся из кэша | Принято |
| [0010](0010-speaker-resolution.md) | Гибридное разрешение участников (`attendee` / `mentioned_only`), `UserLink` и `TalkStats` | Принято |
| [0011](0011-auth-from-desk.md) | Аутентификация и справочник пользователей интегрируются с DIOS IAM / DIO Desk | Принято |
| [0012](0012-llm-client-and-provider-config.md) | Собственный тонкий порт `LlmClient` в MI и ролевая конфигурация моделей | Принято |
| [0013](0013-realtime-progress-ws-and-snapshot.md) | Живой прогресс через `ProgressSnapshot` и мультиплексированный WebSocket `ddf.api.ws` | Принято |
| [0014](0014-event-store-read-api.md) | Читаемый `SqlAlchemyEventStore` DDF используется для бизнес-аудита без тиков прогресса | Принято |
| [0015](0015-cancel-checkpoint-resume.md) | Отмена сохраняет промежуточный результат, продолжение (`resume`) идёт с checkpoint | Принято |
| [0016](0016-no-transcript-edits-glossary-context.md) | Отказ от ручных правок транскрипта (`TranscriptEdit`) в пользу контекста и правки спикеров | Принято |
| [0017](0017-subtitles-and-translation.md) | Бесплатные оригинальные субтитры из `word_timestamps`, динамические имена и оконный перевод | Принято |
