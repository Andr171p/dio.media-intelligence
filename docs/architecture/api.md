# HTTP API и Realtime-прогресс

API строится по принципу **Snapshot-first + Multiplexed WebSocket**: любой экран сразу получает актуальное состояние и процент выполнения обычным `GET`-запросом, а все живые обновления приходят по единому WebSocket-соединению на базе `ddf.api.ws` и `ddf.application.realtime`.

## Принципы взаимодействия с клиентом

- Длительные операции возвращают `202 Accepted`, идентификаторы созданных ресурсов и начальный `ProgressSnapshot`.
- Закрытие вкладки или обрыв сети не влияет на выполнение задач в Temporal.
- При открытии страницы или нажатии `F5` клиент читает `GET` ресурса (включающий актуальный `progress`) — интерфейс никогда не ждёт первого сообщения из сокета и не выглядит «зависшим».
- Если корпоративная сеть блокирует WebSocket, клиент опрашивает тот же `GET` ресурса с интервалом 3 секунды без отдельного специального API на сервере.

## Каркас маршрутов пользовательского контура (`/api/user/v1`)

```text
# Пакетный запуск (N записей + опциональные переводы субтитров + 0..K анализов)
POST   /submissions

# Записи и Timeline
POST   /recordings
GET    /recordings
GET    /recordings/{id}
PATCH  /recordings/{id}
POST   /recordings/{id}/sources
POST   /recordings/{id}/preparations
GET    /recordings/{id}/timeline
GET    /recordings/{id}/chapters
GET    /recordings/{id}/chapters.vtt                  # WebVTT chapters для видеоплеера
GET    /recordings/{id}/events

# Участники, спикеры и сводка времени речи (TalkStats)
GET    /recordings/{id}/participants
PATCH  /recordings/{id}/participants/{participant_id}
POST   /recordings/{id}/participants/merge
POST   /recordings/{id}/speaker-clusters/{cluster_id}/assign

# Субтитры и перевод
GET    /recordings/{id}/subtitles
POST   /recordings/{id}/subtitles/translations
GET    /recordings/{id}/subtitles/{track_id}          # JSON cues с динамическими именами спикеров
GET    /recordings/{id}/subtitles/{track_id}.vtt      # WebVTT (?includeSpeakers=true&sourceId=...)
GET    /recordings/{id}/subtitles/{track_id}.srt      # SubRip

# Анализы
POST   /analyses
GET    /analyses
GET    /analyses/{id}
GET    /analyses/{id}/findings
POST   /analyses/{id}/cancel
POST   /analyses/{id}/resume
GET    /analyses/{id}/events

# Доказательства и медиа-доступы (deep links)
GET    /evidence/{id}
POST   /recordings/{id}/playback-grant

# Единый мультиплексированный канал прогресса (DDF Realtime)
WS     /ws
```

Контур администратора для управления шаблонами анализа вынесен в `/api/admin/v1/analysis-profiles`.

## Протокол Realtime-прогресса на базе `ddf.api.ws`

Вместо открытия множества параллельных SSE-потоков (особенно при пакетной загрузке `N` записей и запуске нескольких анализов) используется штатный WebSocket-стек `py-ddd-framework`:

1. **Подключение и защита (`create_ws_admitter` + `serve_websocket`):**
   - проверяет токен пользователя, применяет `RedisRateLimiter` на частоту подключений и захватывает распределённый `ConcurrencyLease` на число активных соединений пользователя.
2. **Подписка на ресурсы (`handle_subscription_commands`):**
   - клиент отправляет команду `subscription.subscribe` с объектом `Subscription`:
     - `{"topic": "recording.progress", "key": "<recording_id>"}`
     - `{"topic": "subtitles.progress", "key": "<track_id>"}`
     - `{"topic": "analysis.progress", "key": "<analysis_id>"}`
   - прикладной `RoomResolver` проверяет право доступа пользователя к запрошенному ресурсу, привязывает соединение к комнате `Room` в `ConnectionManager` и сразу отправляет текущий `ProgressSnapshot` (исключая пропуск событий между `GET` и установкой подписки).
3. **Масштабирование между инстансами API:**
   - воркеры подготовки, перевода, анализа и консьюмер событий Media публикуют обновления через `RealtimePublisher` (`ddf.infra.realtime.rabbit` или `ddf.infra.realtime.redis`), который доставляет событие во все реплики API, держащие подписчиков данной `Room`.

## Структура `ProgressSnapshot`

Единый контракт прогресса встраивается в HTTP-ответы активных ресурсов и отправляется в событиях WebSocket:

```json
{
  "entityType": "recording",
  "entityId": "019404b8-7c10-7000-8000-000000000001",
  "status": "processing",
  "stage": "processing_media",
  "percent": 52,
  "message": "Анализ ключевых кадров экрана (18 из 34)",
  "subtasks": {
    "transcription": {"status": "completed", "completed": 4, "total": 4},
    "ocr": {"status": "running", "completed": 18, "total": 34},
    "vision": {"status": "running", "completed": 21, "total": 34}
  },
  "updatedAt": "2026-12-27T14:05:10Z"
}
```

### Веса сквозной шкалы прогресса

- **`Recording` (`0..100%`):**
  - `0–5%` — проверка источников и планирование;
  - `5–70%` — выполнение задач в `dio.media.srv` (плавно обновляется от `media.processing.job.progressed`, взвешиваясь по длительности/размеру `RecordingSource`);
  - `70–80%` — потоковый импорт `TimelineRevision` и нарезка оригинальных субтитров;
  - `80–99%` — склейка чанков, шаги `SpeakerResolutionAgent` и расчёт `TalkStats`;
  - `100%` — публикация готовой записи.
- **`AnalysisRun` (`0..100%`):**
  - в статусе `waiting_inputs` агрегирует прогресс подготовки входных `Recording` (*«Подготовка записей: 2 из 3 готовы (68%)»*);
  - в статусе `running`: `0–10%` фиксация снимков, `10–55%` разбор смысловых окон, `55–85%` шаги `AgentRuntime` (с описанием текущего действия агента), `85–100%` синтез и проверка `Evidence`.
