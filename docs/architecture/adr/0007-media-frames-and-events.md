# ADR 0007. Извлечение кадров, lifecycle и прогресс приходят из Media через `dios.events`

## Статус

Принято.

## Контекст

Агенту разрешения спикеров, агенту анализа и deep links нужны точные кадры видео по произвольным таймкодам. Постоянный HTTP-опрос статусов `ProcessingJob` создаёт лишнюю нагрузку и не даёт плавного прогресс-бара по мере распознавания чанков и кадров.

## Решение

MI опирается на реализованные возможности `dio.media.srv`:

1. Для точечного получения снимков экрана используется операция `frame_extraction` (до 32 таймкодов за запрос, политика `hold_last` с возвратом `requested_ms`, `actual_ms` и `generated_asset_id`).
2. Консьюмер MI подписывается на RabbitMQ topic exchange `dios.events` (`EventEnvelope` из DDF):
   - надёжные outbox-события `media.asset.*` и `media.processing.job.started|succeeded|failed|cancelled` отправляют **Temporal Signal** в ожидающий workflow (редкий HTTP `GET` сохраняется только как резервный fallback);
   - throttled-события `media.processing.job.progressed` (`persist=False`) питают `ProgressTracker` для живого прогресс-бара без записи в БД MI.

## Последствия

- Ожидание завершения Media jobs становится реактивным и мгновенным.
- Повторные запросы тех же кадров дедуплицируются в Media по `fingerprint`.
