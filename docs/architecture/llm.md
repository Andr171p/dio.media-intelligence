# Вызов моделей

MI обращается к языковым моделям через собственный тонкий порт **`LlmClient`** в слое `application/agent` и его инфраструктурную реализацию в `infra/llm` (в `py-ddd-framework` нет AI-модуля — маршрутизация по ролям и учёт вызовов полностью принадлежат MI).

Поскольку актуальные провайдеры (AI Tunnel, Yandex Cloud и будущий единый шлюз LiteLLM Proxy) предоставляют OpenAI-compatible API, в `infra/llm` достаточно единого адаптера поверх `AsyncOpenAI` с конфигурацией подключений и каталогом возможностей моделей.

## Контракт `LlmClient`

```python
class LlmClient(Protocol):
    async def generate(self, request: LlmRequest) -> LlmResponse: ...

    async def generate_structured(
        self,
        request: StructuredLlmRequest,
    ) -> StructuredLlmResponse: ...
```

Запрос задаёт функциональную **роль модели** (или конкретный `ModelRef` из зафиксированного снимка запуска), сообщения, JSON Schema, список доступных инструментов и лимиты токенов. Ответ возвращает распарсенную структуру или tool calls, фактический `usage` (входные/выходные/reasoning токены и стоимость при наличии) и `provider_request_id`.

Финальная валидация JSON Schema и проверка алиасов `Evidence` всегда выполняются на стороне MI, независимо от встроенного режима structured output конкретного провайдера.

## Роли моделей в сервисе

Разные шаги пайплайна требуют разного баланса скорости, цены и способности к рассуждению. Код use cases запрашивает роль, а конкретная модель назначается конфигурацией окружения:

| Роль | Где используется | Требуемые возможности |
|---|---|---|
| `speakers` | Сшивка пустых стыков чанков и `SpeakerResolutionAgent` | Tool calling + structured output |
| `translation` | Оконный перевод `SubtitleCue` с учётом глоссария | Быстрый structured output, низкая задержка |
| `extraction` | Первичный разбор смысловых окон `Timeline` | Большой контекст, быстрый structured output |
| `investigation` | Цикл доисследования `AnalysisInvestigationAgent` | Сильный tool calling и reasoning |
| `synthesis` | Финальная сборка отчёта по JSON Schema профиля | Строгий structured output высокой точности |

При старте `AnalysisRun` (в момент `freeze_inputs`) фактическое отображение ролей на конкретные модели (`provider` + `model_id`) сохраняется в `model_snapshot`. Это гарантирует консистентность ключа кэша и безопасный `resume` даже после изменения `.env` администратором.

## Конфигурация провайдеров и ролей

Секреты подключения и назначение ролей разделены по тому же принципу, что и в `dio.media.srv`:

```env
AITUNNEL_API_KEY=...
AITUNNEL_BASE_URL=https://api.aitunnel.ru/v1
AITUNNEL_TIMEOUT=120

YANDEX_CLOUD_API_KEY=...
YANDEX_CLOUD_FOLDER_ID=...
YANDEX_CLOUD_BASE_URL=https://llm.api.cloud.yandex.net/v1
YANDEX_CLOUD_TIMEOUT=120

LLM_SPEAKERS__PROVIDER=aitunnel
LLM_SPEAKERS__ID=gemini-3.5-flash
LLM_TRANSLATION__PROVIDER=aitunnel
LLM_TRANSLATION__ID=gemini-3.5-flash-lite
LLM_EXTRACTION__PROVIDER=aitunnel
LLM_EXTRACTION__ID=gemini-3.5-flash
LLM_INVESTIGATION__PROVIDER=aitunnel
LLM_INVESTIGATION__ID=gpt-5.4-mini
LLM_SYNTHESIS__PROVIDER=aitunnel
LLM_SYNTHESIS__ID=gpt-5.4-mini
```

При запуске процесса MI валидирует конфигурацию: каждая роль должна ссылаться на настроенный провайдер и модель, поддерживающую необходимые для этой роли возможности (`tools`, `structured_output`).

Переезд на корпоративный **LiteLLM Proxy** в будущем сводится к переключению провайдера/адреса в конфигурации `infra/llm` без правок `AgentRuntime` и доменной логики.

## Учёт платных вызовов и идемпотентность шагов

Каждый платный запрос к LLM фиксируется по аналогии с `InferenceCall` в `dio.media.srv`:

- привязка к запуску (`recording_preparation_id`, `subtitle_track_id` или `analysis_run_id`) и детерминированному ключу шага (`step_key`);
- сохранение статуса вызова, токенов `usage`, времени ответа и `provider_request_id`;
- если Temporal повторяет activity после сетевого сбоя воркера, уже успешно сохранённый ответ по тому же `step_key` переиспользуется из checkpoint без повторного списания бюджета.
