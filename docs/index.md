# Документация Media Intelligence

Сервис анализа аудио- и видеозаписей в экосистеме DIOS.

## С чего начать

1. [Продуктовое назначение](product/overview.md) — зачем нужен сервис, какие боли он решает и где его границы в DIOS.
2. [Функционал](product/features.md) — ключевые пользовательские возможности первой версии.
3. [Обзор архитектуры](architecture/overview.md) — ядро наблюдений, подключаемые модули и границы с `dio.media.srv` и `DDF`.
4. [Жизненный цикл данных](architecture/lifecycle.md) — сквозной путь от загрузки `N` записей до спикеров, субтитров и анализов.

## Разделы

### Продукт

- [Назначение и место в экосистеме](product/overview.md)
- [Функционал](product/features.md)
- [Пользовательские сценарии](product/user-flows.md)
- [Состояния интерфейса и прогресс](product/ui-states.md)

### Архитектура

- [Карта раздела](architecture/README.md)
- [Обзор архитектуры](architecture/overview.md)
- [Доменная модель](architecture/domain-model.md)
- [Жизненный цикл данных](architecture/lifecycle.md)
- [Источники и пакетная загрузка](architecture/ingestion.md)
- [Подготовка записей и режимы глубины](architecture/preparation.md)
- [Нормализованный Timeline](architecture/timeline.md)
- [Участники, разрешение спикеров и статистика речи](architecture/speakers.md)
- [Субтитры и перевод](architecture/subtitles.md)
- [Доказательства (Unified Evidence)](architecture/evidence.md)
- [Профили анализа](architecture/analysis-profiles.md)
- [Движок анализа и Agent Runtime](architecture/analysis-engine.md)
- [Вызов моделей](architecture/llm.md)
- [Отмена и возобновление](architecture/cancellation.md)
- [Интеграция с Media Service](architecture/media-integration.md)
- [Кэш, квоты и качество](architecture/quality-cache-quotas.md)
- [HTTP API и Realtime-прогресс](architecture/api.md)
- [События, EventStore и доставка прогресса](architecture/events.md)
- [Технологический стек и модули DDF](architecture/stack.md)
- [Архитектурные решения (ADR)](architecture/adr/README.md)

### Идеи и предложения

- [Раздел идей](ideas/README.md)

### Разработка

- [Быстрый старт](development/getting-started.md)
- [Бортовой журнал](runbooks/README.md)
