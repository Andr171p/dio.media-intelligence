# Жизненный цикл данных

Сервис объединяет независимые доменные процессы в бесшовный пользовательский конвейер: от пакетной загрузки `N` записей до готового `Timeline`, участников со статистикой речи, переведённых субтитров и бизнес-анализов.

```mermaid
flowchart TD
    Upload["Прямая загрузка 1..N файлов в Media Service (S3)"]
    Prep["RecordingPreparationWorkflow (по каждой записи)"]
    TL["Опубликованная TimelineRevision"]
    OrigSub["Оригинальная дорожка SubtitleTrack (0 токенов)"]
    Chap["Смысловые главы TimelineChapter (параллельно)"]
    Spk["SpeakerResolutionAgent -> SpeakerRevision + TalkStats + Evidence"]

    TrSub["SubtitleTranslationWorkflow (перевод на выбранные языки)"]
    Prof["Опубликованная AnalysisProfileVersion"]
    Ana["AnalysisWorkflow -> Findings + Evidence"]

    Upload --> Prep --> TL
    TL --> OrigSub --> TrSub
    TL --> Chap --> Ana
    TL --> Spk
    TL --> Ana
    Spk --> Ana
    Prof --> Ana
    Spk -.->|"Динамические имена спикеров"| OrigSub
    Spk -.->|"Динамические имена спикеров"| TrSub
```

## 1. Подготовка записи (`RecordingPreparationWorkflow`)

Выполняется один раз для каждой `Recording` (при необходимости доготовки под более требовательный профиль создаёт новую ревизию без простоя старой):

1. **Планирование и запуск Media jobs:** по режиму `effort` (`fast` | `balanced` | `deep`) и типу источников формируются задачи `video_analysis` или `transcribe` в `dio.media.srv` (всегда с `word_timestamps=True`, а для видео встреч — с `content_type="screen_share"`).
2. **Событийное ожидание с живым прогрессом:** консьюмер RabbitMQ принимает `media.processing.job.progressed` и обновляет прогресс-бар клиента через `ProgressTracker` и `ddf.realtime`, а при получении `media.processing.job.succeeded` отправляет **Temporal Signal** в workflow.
3. **Импорт `TimelineRevision`:** потоковое чтение `transcript.json` и `timeline.jsonl` с сохранением смещений `offset_ms`, наблюдений `vision.observations` и матрицы пересечения чанков `speaker_overlaps`.
4. **Сборка оригинальных субтитров:** детерминированная нарезка `SubtitleCue` по словам и публикация `SubtitleTrack(kind="original")`. Если заказаны переводы — параллельно стартует `SubtitleTranslationWorkflow`.
5. **Параллельное обогащение шкалы (главы + спикеры):**
   - **смысловые главы (`TimelineChapter`):** быстрая модель по сжатому конспекту речи и сменам сцен экрана формирует непрерывное оглавление в стиле YouTube (сбой этого шага не блокирует готовность записи);
   - **разрешение участников и спикеров:** сшивка локальных дорожек чанков, работа `SpeakerResolutionAgent` (с точечным добором кадров `frame_extraction` и поиском `UserLink` в справочнике сотрудников), материализация `Evidence`, расчёт `TalkStats` и публикация `SpeakerRevision`.
6. **Готовность записи:** `Recording` переходит в `ready` (или `partial`), публикует публичное событие `mi.recording.ready` и будит ожидающие `AnalysisWorkflow`.

Начиная с этого момента пользователь уже может полноценно смотреть видео с субтитрами, видеть статистику речи, фильтровать реплики по участникам и корректировать спикеров, даже если запущенный глубокий анализ ещё продолжается.

## 2. Перевод субтитров (`SubtitleTranslationWorkflow`)

Независимый быстрый процесс: может стартовать автоматически сразу после появления оригинальной дорожки или запускаться пользователем позже в любой момент. Переводит `SubtitleCue` окнами с учётом `Recording.context`, публикуя прогресс по окнам и финальное событие `mi.subtitles.ready`.

## 3. Настройка профилей анализа

Администратор создаёт и проверяет черновик `AnalysisProfile`, тестирует его на реальной записи и публикует неизменяемую `AnalysisProfileVersion`. Этот процесс полностью отделён от потока пользовательских загрузок.

## 4. Выполнение анализа (`AnalysisWorkflow`)

Может запускаться двумя способами:

- **Сразу при загрузке `N` записей** (через пакетный `Submission`): `AnalysisRun` создаётся в статусе `waiting_inputs`, отображает агрегированный прогресс подготовки входных записей, а сразу после их готовности автоматически переходит к анализу.
- **По уже готовым записям из библиотеки:** мгновенно проверяет кэш снимка, при необходимости инициирует доготовку недостающих модальностей, фиксирует `AnalysisInput(recording_id, timeline_revision_id, speaker_revision_id)` и запускает `AnalysisEngine`.

По завершении сохраняются проверенные `Finding` и ссылки `FindingEvidence`, публикуется событие `mi.analysis.completed` (для отправки уведомления пользователю через DIOS Notification), а запуск переводится в `completed` или `partial`.
