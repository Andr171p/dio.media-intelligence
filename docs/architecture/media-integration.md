# Интеграция с Media Service

`dio.media.srv` отвечает за физическое хранение объектов в S3, антивирусный контроль и вычислительно тяжёлую обработку медиа. MI работает поверх его сервисного API (`/api/service/v1` с заголовком `X-Media-Namespace`) и событийной шины RabbitMQ (`dios.events`).

## Прямая загрузка без проксирования байтов

```mermaid
sequenceDiagram
    participant UI as MI Frontend
    participant MI as Media Intelligence
    participant Media as dio.media.srv
    participant S3 as Object Storage (S3)
    participant Rabbit as RabbitMQ (dios.events)

    UI->>Media: Создать upload session
    UI->>S3: Multipart upload файла напрямую
    UI->>Media: Завершить загрузку
    Media->>Media: Проверка MIME и антивирусное сканирование
    Media->>Rabbit: media.asset.ready
    UI->>MI: Создать запись / Submission с asset_id
    MI->>Media: Проверить Asset и метаданные (/api/service/v1/assets/{id})
    MI->>Media: Создать processing job
```

MI никогда не пропускает видео- и аудиопотоки через свой HTTP-контур. Для воспроизведения в плеере или скачивания кадра MI запрашивает у Media короткоживущий `download grant`.

## Используемые операции `dio.media.srv`

| Операция | Когда вызывается MI | Ключевые особенности контракта |
|---|---|---|
| `transcribe` | Аудиозаписи (`audio/*`) | Поддерживает профили `fast` и `accurate`, `word_timestamps`, `diarization`. При чанковой диаризации возвращает `speaker_scope="chunk"` и матрицу пересечений `speaker_overlaps` |
| `video_analysis` | Видеозаписи (`video/*`) | Параллельно выполняет отбор ключевых кадров (`general` / `screen_share`), транскрибацию аудиодорожки, OCR и Vision, публикуя `transcript.json` и `timeline.jsonl` |
| `frame_extraction` | Агент разрешения спикеров, агент исследования анализа, превью `Evidence` и deep links | Принимает `1..32` меток `timestamps_ms` (канонизируются для переиспользования `fingerprint`), `max_side` и `format` (`jpeg` / `png`). Использует стратегию **`hold_last`** (важно для редких ключевых кадров экранных записей), возвращает `requested_ms`, `actual_ms` и `generated_asset_id` каждого кадра |
| `ocr` / `vision` | Точечный доанализ извлечённого кадра в `AgentRuntime` | Вызываются поверх `asset_id` кадра, полученного из `frame_extraction`, когда базового сэмплинга `video_analysis` не хватило |

Идемпотентность на стороне Media обеспечивается `fingerprint` спецификации: повторный запрос с тем же исходным `Asset` и теми же параметрами возвращает уже готовый результат без повторного платного инференса.

## Чтение артефактов обработки

После завершения `transcribe` или `video_analysis` MI потоково импортирует артефакты (через `iter_download` и инкрементальный парсинг `ijson` / JSONL без загрузки больших файлов целиком в RAM):

1. **`transcript.json`:**
   - `segments` — реплики с глобальными `started_ms`, `ended_ms`, `speaker` (включая чанковый неймспейс `0:speaker_0`) и массивом `words` (нужен для нарезки субтитров `SubtitleCue`);
   - `speaker_overlaps` (`ChunkSpeakerOverlap[]`) — вычисленная в Media до обрезки overlap-зоны статистика пересечения локальных спикеров соседних чанков (`left_speaker`, `right_speaker`, `overlap_ms`, `matched_words`), служащая главным детерминированным сигналом склейки голосов в MI.
2. **`timeline.jsonl`:**
   - поток `VisualObservation` по отобранным кадрам: `frame_index`, `timestamp_ms`, `reason`, `ocr` (`text`, `width`, `height`, `lines` с нормализованными полигонами) и `vision` (`kind`, `description`, массив фактов `observations` и `limitations`).
3. **`result` самой `ProcessingJob`:**
   - точная `duration_ms`, флаги `partial`, `selection_budget_exhausted` и счётчики успешных/упавших вызовов для формирования честных `limitations` записи.

## Событийная интеграция через RabbitMQ (`dios.events`)

Вместо постоянного HTTP-опроса статусов MI подписывается на topic exchange `dios.events` (routing keys `{event_type}.v{version}`), где все сообщения упакованы в стандартный `EventEnvelope` из DDF.

События Media делятся на два контура с разной гарантией доставки:

### 1. Надёжные lifecycle-события (через Outbox Media, `persist=True`)

- `media.asset.ready`, `media.asset.rejected`, `media.asset.deleted`;
- `media.processing.job.started`, `media.processing.job.succeeded`, `media.processing.job.failed`, `media.processing.job.cancelled` (несут `job_id`, `asset_id`, `namespace`, `operation`, а при сбое — `failure_code`).

**Реакция MI:** консьюмер находит связанную `RecordingPreparation` (или ожидающий вызов `frame_extraction`) и отправляет **Temporal Signal** в соответствующий workflow, пробуждая его за миллисекунды. Редкий страховочный HTTP `GET` статуса job (раз в 45–60 секунд) остаётся только как защита на случай длительной недоступности брокера.

### 2. События живого прогресса (best-effort, `persist=False`, троттлинг ~1.5 сек)

- `media.processing.job.progressed` (`job_id`, `asset_id`, `operation`, `phase`, `completed`, `total`).

**Реакция MI:** эти сообщения **не пишутся** в `EventStore` или `Outbox` MI и не дёргают Temporal. Консьюмер агрегирует прогресс по источникам записи, обновляет `ProgressSnapshot` в `RedisCache` и транслирует обновление в комнаты `ddf.realtime` для мгновенной отрисовки прогресс-бара в браузере.

## Межсервисная аутентификация

Пользовательский контур аутентифицирует DIOS access token через IAM-клиент (`SrvIamClient`). Сервисные вызовы MI -> Media выполняются по `/api/service/v1` с изоляцией данных по `X-Media-Namespace`. При переходе платформы на выделенные service accounts адаптер `SrvBaseClient` переключается на сервисный токен на уровне конфигурации `infra`.
