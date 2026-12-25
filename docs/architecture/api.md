# HTTP API и прогресс выполнения

API отдаёт ресурсы обычными GET-запросами. Долгие операции возвращают идентификатор задачи, а UI следит за прогрессом отдельно. Закрытие вкладки не останавливает подготовку и анализ: работа идёт в Temporal.

## Принципы

- Команда создаёт или меняет ресурс и сразу отвечает идентификатором.
- Снимок состояния всегда можно прочитать повторно.
- Поток событий ускоряет обновление экрана. Источником истины остаётся сохранённое состояние.
- После возврата на вкладку UI сначала читает снимок, затем продолжает ленту с курсора.

Непрочитанные уведомления закрывают другой вопрос: что случилось, пока пользователя не было. Прогресс отвечает, в каком состоянии задача сейчас.

## Каркас маршрутов

Пользовательский контур:

```text
POST   /api/recordings
POST   /api/recordings/{id}/sources
POST   /api/recordings/{id}/preparations
GET    /api/recordings/{id}
GET    /api/recordings/{id}/timeline
GET    /api/recordings/{id}/events
GET    /api/recordings/{id}/events/stream

POST   /api/analyses
GET    /api/analyses/{id}
GET    /api/analyses/{id}/result
POST   /api/analyses/{id}/cancel
POST   /api/analyses/{id}/resume
GET    /api/analyses/{id}/events
GET    /api/analyses/{id}/events/stream

GET    /api/recordings/{id}/media?source=&t=
GET    /api/evidence/{id}
```

Административные профили живут отдельно: `/api/admin/analysis-profiles`.

Команды длительной обработки возвращают `202` и идентификатор. Чтение доступно обычным GET даже без открытого потока.

## Снимок и лента

Для анализа UI использует три чтения:

1. `GET /api/analyses/{id}` — статус, этап, ограничение, ошибка, признак возможности продолжить.
2. `GET /api/analyses/{id}/events?pagination=cursor&cursor=` — догон ленты.
3. `GET /api/analyses/{id}/events/stream?cursor=` — SSE с текущего места.

То же относится к подготовке записи.

Курсор ленты — opaque cursor DDF. У SSE тот же курсор можно передать через `Last-Event-ID`. Если курсор потерян, достаточно снимка и продолжения потока с текущего момента. Проигрывать всю историю на каждый вход не нужно.

## SSE и fallback на polling

SSE — основной канал прогресса. Подготовка и анализ длятся минуты, пользователю полезно видеть живые этапы.

WebSocket для этого не обязателен. Клиенту почти нечего слать в постоянный сокет: отмена и продолжение — обычные POST.

Если SSE не установился, оборвался или его режет прокси, UI переходит на polling того же GET ленты. Интервал спокойный, порядка 2–5 секунд. На терминальном статусе polling останавливается: `completed`, `partial`, `failed`, `cancelled`. Пока идёт запасной режим, клиент периодически снова открывает SSE.

Серверу отдельная модель polling не нужна. Нужны снимок, лента с курсором и одинаковый курсор в HTTP и SSE.

## Какие события видит пользователь

Поток передаёт прикладные этапы:

```text
analysis.started
preparation.progress
timeline.ready
extraction.progress
investigation.frames_requested
evidence.validated
analysis.completed
analysis.partial
analysis.cancelled
analysis.failed
```

Токены модели и внутренние рассуждения агента остаются во внутренних трассах. На границе HTTP сохранённое событие превращается в публичный progress DTO: тип, текст для UI, статус, курсор.

## Как это хранится

```mermaid
flowchart TD
    Aggregate["Изменение агрегата"]
    DomainEvent["Domain Event"]
    Store["DDF EventStore"]
    Snapshot["GET снимка"]
    Feed["GET / SSE / polling"]

    Aggregate --> DomainEvent
    DomainEvent --> Store
    Aggregate --> Snapshot
    Store --> Feed
```

Событие пишется в той же транзакции, что и смена статуса. SSE только читает уже сохранённое. Повторное подключение с курсором не дублирует состояние UI: снимок идемпотентен.

Для горизонтального масштабирования API лента читается из БД или рассылается через Redis pub/sub. Память одного процесса не должна быть единственным каналом.

Подробности чтения журнала: [События и прогресс](events.md). Отмена и продолжение: [Отмена и возобновление](cancellation.md).
