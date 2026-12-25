# Документация Media Intelligence

Сервис анализа аудио- и видеозаписей в экосистеме DIOS.

## С чего начать

1. [Продуктовое назначение](product/overview.md) — зачем нужен сервис и где его границы.
2. [Функционал](product/features.md) — основные пользовательские возможности.
3. [Обзор архитектуры](architecture/overview.md) — устройство сервиса и ключевые объекты.
4. [Жизненный цикл данных](architecture/lifecycle.md) — подготовка записи, настройка профиля и запуск анализа.

## Разделы

### Продукт

- [Назначение и место в экосистеме](product/overview.md)
- [Функционал](product/features.md)

### Архитектура

- [Обзор](architecture/overview.md)
- [Доменная модель](architecture/domain-model.md)
- [Жизненный цикл данных](architecture/lifecycle.md)
- [Подготовка записей](architecture/preparation.md)
- [Timeline](architecture/timeline.md)
- [Разрешение спикеров](architecture/speakers.md)
- [Профили анализа](architecture/analysis-profiles.md)
- [Движок анализа](architecture/analysis-engine.md)
- [Вызов моделей](architecture/llm.md)
- [Отмена и возобновление](architecture/cancellation.md)
- [Доказательства](architecture/evidence.md)
- [Интеграция с Media Service](architecture/media-integration.md)
- [Источники записей](architecture/ingestion.md)
- [Кэш, квоты и качество](architecture/quality-cache-quotas.md)
- [HTTP API и прогресс](architecture/api.md)
- [События и прогресс](architecture/events.md)
- [Стек](architecture/stack.md)
- [Архитектурные решения (ADR)](architecture/adr/README.md)

### Идеи и предложения

- [Раздел идей](ideas/README.md)

### Разработка

- [Быстрый старт](development/getting-started.md)
- [Бортовой журнал](runbooks/README.md)
