# Доменная модель

Модель данных разделяет логическую запись, её операционную подготовку, неизменяемую временную шкалу наблюдений, единый реестр доказательств и независимые производные проекции (участники со спикерами, субтитры и запуски анализа).

## Связи сущностей

```mermaid
erDiagram
    RECORDING ||--o{ RECORDING_SOURCE : "содержит источники"
    RECORDING ||--o{ RECORDING_PREPARATION : "запуски подготовки"
    RECORDING ||--o{ TIMELINE_REVISION : "владеет ревизиями шкалы"
    RECORDING ||--o{ SPEAKER_REVISION : "владеет ревизиями состава"
    RECORDING ||--o{ SUBTITLE_TRACK : "владеет дорожками субтитров"

    TIMELINE_REVISION ||--o{ TIMELINE_REVISION_SOURCE : "фиксирует источники и overlaps"
    TIMELINE_REVISION ||--o{ TIMELINE_ITEM : "содержит наблюдения"
    TIMELINE_REVISION ||--o{ TIMELINE_CHAPTER : "делится на смысловые главы"
    TIMELINE_REVISION ||--o{ EVIDENCE : "якорит доказательства"
    TIMELINE_REVISION ||--o{ SUBTITLE_TRACK : "основа субтитров"

    SUBTITLE_TRACK ||--o{ SUBTITLE_CUE : "содержит реплики-титры"

    SPEAKER_REVISION ||--o{ PARTICIPANT : "присутствующие и упомянутые"
    SPEAKER_REVISION ||--o{ SPEAKER_CLUSTER : "склеенные голоса"
    SPEAKER_CLUSTER }o--o| PARTICIPANT : "привязан к участнику"
    PARTICIPANT ||--o{ PARTICIPANT_EVIDENCE : "подтверждается"
    SPEAKER_CLUSTER ||--o{ SPEAKER_CLUSTER_EVIDENCE : "подтверждается"
    EVIDENCE ||--o{ PARTICIPANT_EVIDENCE : "ссылка"
    EVIDENCE ||--o{ SPEAKER_CLUSTER_EVIDENCE : "ссылка"

    ANALYSIS_PROFILE ||--o{ ANALYSIS_PROFILE_VERSION : "публикует версии"
    ANALYSIS_RUN }o--|| ANALYSIS_PROFILE_VERSION : "использует версию"
    ANALYSIS_RUN ||--o{ ANALYSIS_INPUT : "закрепляет снимки записей"
    RECORDING ||--o{ ANALYSIS_INPUT : "входит в анализ"
    ANALYSIS_RUN ||--o{ FINDING : "формирует выводы"
    FINDING ||--o{ FINDING_EVIDENCE : "опирается на"
    EVIDENCE ||--o{ FINDING_EVIDENCE : "ссылка"
```

## Два сценария работы с несколькими файлами

1. **Части одной встречи** (запись прервалась и продолжилась вторым файлом):
   - один `Recording`;
   - несколько упорядоченных `RecordingSource` со смещением `offset_ms`;
   - единая сквозная шкала `TimelineRevision` и единый состав `SpeakerRevision`.
2. **Несколько независимых встреч** (серия еженедельных статусов или связанных обсуждений):
   - `N` отдельных `Recording`;
   - общий `AnalysisRun` с упорядоченным набором `AnalysisInput`;
   - в контексте модели явно обозначаются границы и даты каждой записи.

## Почему в домене нет `TranscriptEdit`

Ручное построчное редактирование транскрипта сознательно исключено из домена:

- пользователи аналитического сервиса не вычитывают многочасовые стенограммы вручную;
- искажения специфических терминов и названий (например, «Бристоль», «Алвиса», внутренние аббревиатуры) решаются передачей **контекста/глоссария** (`Recording.context`), который учитывается и агентом спикеров, и переводом субтитров, и движком анализа;
- отказ от `TranscriptEdit` избавляет систему от сквозного счётчика `transcript_revision`, накладных `COALESCE`-запросов при каждом чтении `Timeline` и рассинхронизации текста с таймкодами отдельных слов для субтитров.

## Основные агрегаты и сущности

### `Recording` и `RecordingSource`

`Recording` — бизнес-карточка записи: организация, автор, `title`, свободный `context` (тема встречи и глоссарий), `recorded_on`, `language`, запрошенный режим глубины `effort` (`fast` | `balanced` | `deep`), статус (`draft`, `uploading`, `processing`, `ready`, `partial`, `failed`), ссылки на активные `current_timeline_revision_id` и `current_speaker_revision_id`, а также сводка ограничений `limitations`.

`RecordingSource` — конкретный исходный файл в `dio.media.srv` (`asset_id`, `origin`, `capture`, `position`, `offset_ms`, `duration_ms`, технические `meta`).

### `RecordingPreparation`

Операционное состояние текущего или исторического прогона подготовки вынесено из корневого агрегата `Recording` в отдельную сущность `RecordingPreparation` (`recording_id`, `effort`, активные `media_jobs`, рабочий `timeline_revision_id`, текущий этап, ошибка). Это позволяет Temporal-воркерам и консьюмеру событий Media обновлять ход выполнения без постоянных блокировок `FOR UPDATE` на карточке `Recording`.

### `TimelineRevision`, `TimelineRevisionSource` и `TimelineItem`

`TimelineRevision` — неизменяемый после публикации снимок нормализованной шкалы (`building` -> `ready` | `failed`, задел `live`). Пока собирается новая ревизия, пользователи и анализы продолжают читать предыдущую `ready`.

`TimelineRevisionSource` фиксирует вклад каждого источника в ревизию: `offset_ms`, `duration_ms`, `processing_job_id`, ссылки на артефакты Media и статистику пересечения спикеров на стыках чанков (`speaker_overlaps`).

`TimelineItem` — элемент шкалы (`speech`, `visual`, `gap`) с полями быстрого поиска (`start_ms`, `end_ms`, `speaker_key`, `text`) и гибким `payload` (включая `vision.observations`, `vision.limitations` и метаданные `ocr`). Сырой `speaker_key` не переписывается при переименовании людей — отображаемое имя разрешается через `SpeakerRevision`.

`TimelineChapter` — смысловая глава оглавления ревизии (`position`, непрерывный интервал `start_ms..end_ms`, `title`, `summary`, опциональный `preview_item_id` ключевого кадра). Главы формируют навигацию в плеере (как на YouTube) и служат естественными смысловыми границами окон для `AnalysisEngine`.

### `Evidence` (Единый модуль доказательств)

`Evidence` — проверяемый якорь на факт внутри `(recording_id, timeline_revision_id, source_id)`:

- `kind`: `transcript_quote`, `frame`, `ocr_region`, `visual_observation`, `media_range`;
- `start_ms`, `end_ms`;
- `reference: Mapping[str, object]` (ссылка на `timeline_item_id`, `frame_asset_id` из `frame_extraction`, цитата, нормализованный полигон OCR).

На один и тот же `Evidence` могут ссылаться и карточки участников/спикеров (`ParticipantEvidence`, `SpeakerClusterEvidence`), и выводы бизнес-анализа (`FindingEvidence`).

### `SpeakerRevision`, `Participant`, `SpeakerCluster` и `TalkStats`

`SpeakerRevision` — версионированный снимок людей, голосовых дорожек и общей сводки речи записи (`RecordingTalkSummary`).

`Participant` — человек в контексте записи:

- `presence`: `attendee` (реально присутствовал на записи, даже если молчал всю встречу) или `mentioned_only` (только упоминался в речи или в документах на экране);
- `display_name`, `aliases` (склеенные варианты имени и инициалов), `role_hint`;
- `user: UserLink | None` — связь с реальным пользователем экосистемы DIOS (`id`, `origin`, `confidence`);
- `confidence` (`high` | `medium` | `low`), `origin` (`automatic` | `user` | `connector`);
- `talk_stats: Mapping[str, object] | None` — суммарное время речи, доля участия, число реплик и слов (валидируется Pydantic-контрактом в `application`; у `mentioned_only` всегда `None`).

`SpeakerCluster` — глобальная голосовая дорожка записи:

- объединяет набор сырых ключей `raw_speaker_keys` из `TimelineItem.speaker_key` (после склейки чанков);
- ссылается на `participant_id` (строго с `presence=attendee`), несёт `binding_confidence`, флаги `accepted` и `is_mixed`, а также `talk_stats: Mapping[str, object] | None`.

Аналитические и диагностические структуры (`talk_stats`, `talk_summary`, `resolution_meta`, `speaker_overlaps`, `media_jobs`, `checkpoint`) намеренно хранятся в домене как `Mapping[str, object]` без лишних DTO-обёрток, а простые обновления полей выполняются в `application` через `ddf.domain.utils.apply_changes` и `update_versioned`.

### `SubtitleTrack` и `SubtitleCue`

`SubtitleTrack` — дорожка субтитров, привязанная к `(recording_id, timeline_revision_id)`:

- `kind`: `original` (собирается автоматически и бесплатно из таймкодов слов при подготовке) или `translated` (перевод на выбранный `language`);
- `status`: `pending` -> `processing` -> `ready` | `failed`.

`SubtitleCue` — короткий экранный титр (`1.5–6 сек`, `cue_index`, `source_id`, `start_ms`, `end_ms`, `speaker_key`, `text`). Хранение сырого `speaker_key` позволяет динамически подставлять актуальные имена из последней `SpeakerRevision` без перегенерации и повторного перевода субтитров.

### `AnalysisProfile`, `AnalysisRun`, `AnalysisInput` и `Finding`

`AnalysisProfile` и неизменяемая `AnalysisProfileVersion` хранят декларативный шаблон и его скомпилированный контракт.

`AnalysisRun` — запуск анализа `1..N` записей:

- может создаваться сразу в момент загрузки файлов в статусе `waiting_inputs`, а после готовности всех записей фиксирует неизменяемые `AnalysisInput(recording_id, timeline_revision_id, speaker_revision_id)` и переходит в `running` -> `completed` | `partial` | `cancelled` | `failed`;
- хранит пользовательский контекст запуска, снимки моделей и бюджетной политики, ключ кэша и пошаговый `checkpoint`.

`Finding` — структурированный вывод раздела профиля (`section_key`, `data: Mapping`, `status`, `is_provisional`), связанный с источниками через `FindingEvidence` (`supports` | `contradicts` | `context`).

## Ключевые доменные инварианты

- Источник принадлежит ровно одной записи и одной организации.
- Для любого интервала `TimelineItem`, `SubtitleCue` и `Evidence` выполняется `0 <= start_ms <= end_ms`.
- Опубликованные `TimelineRevision`, `SpeakerRevision` и `AnalysisProfileVersion` неизменяемы.
- Ни одна LLM не создаёт `Evidence` напрямую: модели оперируют только временными алиасами текущего вызова, которые валидирует и материализует `EvidenceMaterializer`.
- Низкая уверенность (`low`) привязки спикера не может быть автоматически принята как установленное авторство (`accepted=True`).
- `AnalysisRun.resume()` допустим только при полном совпадении снимка `AnalysisInput`, версии профиля, моделей и политики исполнения.
