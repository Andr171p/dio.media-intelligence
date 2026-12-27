# Архитектура Media Intelligence

Раздел фиксирует целевую архитектуру сервиса с опорой на платформенный `dio.media.srv` и строительные блоки `py-ddd-framework` (DDF).

## Карта документов

| Документ | О чём |
|---|---|
| [Обзор архитектуры](overview.md) | Модульное ядро, производные проекции, контекст и слои приложения |
| [Доменная модель](domain-model.md) | Агрегаты, связи, отказ от `TranscriptEdit`, инварианты |
| [Жизненный цикл данных](lifecycle.md) | Сквозной процесс от пакетной загрузки `N` записей до субтитров и анализов |
| [Источники и пакетная загрузка](ingestion.md) | `RecordingSource`, пакетный старт `Submission`, задел под коннекторы ВКС |
| [Подготовка и режимы глубины](preparation.md) | Режимы `fast` / `balanced` / `deep`, маппинг в Media, `RecordingPreparation`, квоты |
| [Нормализованный Timeline](timeline.md) | Проекция речи и кадров, сохранение `vision.observations` и `speaker_overlaps` |
| [Участники и спикеры](speakers.md) | `Participant` (`attendee` / `mentioned_only`), `UserLink`, гибридный агент, `TalkStats` |
| [Субтитры и перевод](subtitles.md) | Бесплатная нарезка оригинальных `SubtitleCue`, динамические имена спикеров, LLM-перевод |
| [Доказательства (Evidence)](evidence.md) | Единый реестр проверяемых источников для спикеров и выводов анализа, deep links |
| [Профили анализа](analysis-profiles.md) | Декларативный DSL шаблонов, компиляция JSON Schema и требований подготовки |
| [Движок анализа и Agent Runtime](analysis-engine.md) | Общий `AgentRuntime`, стратегии разбора, инструменты и Temporal workflows |
| [Вызов моделей](llm.md) | Тонкий порт `LlmClient` в MI, роли моделей, провайдеры и учёт платных вызовов |
| [Отмена и возобновление](cancellation.md) | Пошаговые checkpoints, `cancelled` vs `partial`, условия валидного `resume` |
| [Интеграция с Media Service](media-integration.md) | Прямая загрузка, операции (включая `frame_extraction`) и события в `dios.events` |
| [Кэш, квоты и качество](quality-cache-quotas.md) | Ключ снимка анализа, `ConcurrencyLimiter` из DDF, usage ledger и контроль качества |
| [HTTP API и Realtime-прогресс](api.md) | REST-маршруты, `ProgressSnapshot` и WebSocket прогресса на базе `ddf.api.ws` |
| [События и прогресс](events.md) | Разделение ролей `EventStore`, `Outbox`, `PublicEvent` и `ddf.realtime` |
| [Стек и переиспользование DDF](stack.md) | Технологии, карта используемых модулей DDF и структура пакетов `src/` |
| [ADR](adr/README.md) | Зафиксированные архитектурные решения |

## Главный принцип

`dio.media.srv` хранит байты и извлекает первичные мультимодальные сигналы. **Media Intelligence** строит неизменяемую временную шкалу фактов (`TimelineRevision`) и единый контур проверяемых доказательств (`Evidence`), поверх которых независимо работают модули спикеров, субтитров и бизнес-анализа.
