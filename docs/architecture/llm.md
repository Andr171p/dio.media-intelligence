# Вызов моделей

MI вызывает модели через тонкий порт `LlmClient`. SDK и адреса провайдера живут в infra. Application знает роль, схему, tools и бюджет.

Сейчас AI Tunnel и Yandex Cloud доступны через OpenAI-compatible API. Поэтому на старте достаточно одного такого адаптера и разных конфигов подключения. Отдельный Yandex-стек для LLM понадобится только если совместимого API окажется мало: structured output, tool calling или учёт usage.

## Порт

```python
class LlmClient(Protocol):
    async def generate(self, request: LlmRequest) -> LlmResponse: ...

    async def generate_structured(
        self,
        request: StructuredLlmRequest,
    ) -> StructuredLlmResponse: ...
```

В запросе: роль или `ModelRef`, сообщения, схема, tools, лимиты. В ответе: текст или JSON, tool calls, usage, идентификатор запроса провайдера.

Этого хватает для single-pass, hierarchical extraction и Agent Loop. Финальная проверка JSON Schema всё равно выполняется в MI.

Тонкий порт нужен application-слою: вызвать модель по роли, пережить timeout и неизвестный исход, подменить клиент в тестах. Толстый слой «на каждого провайдера свой мир» на старте не нужен.

## Роли моделей

Один анализ использует несколько моделей. Администратор профиля выбирает глубину и бюджет. Имя модели и ключи остаются в конфиге деплоя.

| Роль | Зачем |
|---|---|
| `extraction` | Разбор окон Timeline |
| `investigation` | Agent Loop, tools, кадры |
| `synthesis` | Финальный structured output |
| `speakers` | Спорные склейки имён и привязки |

Роутер ролей — обычный application-компонент: `models.for_role("investigation")`.

На запуске анализа снимок ролей и моделей сохраняется в `AnalysisRun`. Иначе повтор, кэш и resume разъедутся после смены конфига.

## Конфигурация

Секреты провайдера и выбор моделей разделены, как в Media.

Подключение провайдера:

```env
AITUNNEL_API_KEY=...
AITUNNEL_BASE_URL=https://api.aitunnel.ru/v1
AITUNNEL_TIMEOUT=120

YANDEX_CLOUD_API_KEY=...
YANDEX_CLOUD_FOLDER_ID=...
YANDEX_CLOUD_BASE_URL=https://llm.api.cloud.yandex.net/v1
YANDEX_CLOUD_TIMEOUT=120
```

Роли и модели:

```env
LLM_EXTRACTION__PROVIDER=aitunnel
LLM_EXTRACTION__ID=...
LLM_INVESTIGATION__PROVIDER=aitunnel
LLM_INVESTIGATION__ID=...
LLM_SYNTHESIS__PROVIDER=yandex_cloud
LLM_SYNTHESIS__ID=...
LLM_SPEAKERS__PROVIDER=aitunnel
LLM_SPEAKERS__ID=...
```

Каталог возможностей моделей живёт в том же LLM-конфиге: structured output, tools, vision, лимиты токенов. Секреты туда не попадают.

На старте сервис проверяет:

- роль ссылается на известный provider;
- у provider заданы обязательные секреты;
- модель разрешена каталогом;
- у `investigation` есть нужные capabilities, если они объявлены.

Если конкретный провайдер не умеет нужный tool calling, роль `investigation` на него просто не назначается.

Канонический контракт результата — JSON Schema профиля. Адаптер приводит схему к возможностям конкретной модели.

## Переезд на LiteLLM Proxy

LiteLLM появится позже как единая OpenAI-compatible точка входа. Для MI это смена infra и конфига:

```env
LITELLM_BASE_URL=http://litellm:4000
LITELLM_API_KEY=...

LLM_INVESTIGATION__PROVIDER=litellm
LLM_INVESTIGATION__ID=mi-investigation
```

Дальше возможны два спокойных варианта: тот же OpenAI-compatible адаптер смотрит в LiteLLM, либо появляется клиент с тем же портом `LlmClient`.

`LlmClient`, роли, снимок моделей, бюджет и Agent Loop остаются. Каталог capabilities тоже остаётся полезным: proxy не отменяет необходимости знать, умеет ли конкретный alias tools и vision.

Именно поэтому роли лучше называть именами MI, а не именами текущего провайдера.

## Учёт вызовов

Платный вызов проходит тот же контур, что inference в Media: резерв, успех, ошибка, неизвестный исход. Повтор activity не должен слепо оплачивать уже завершённый шаг.

Наблюдаемость строится вокруг `analysis_run_id`, роли, usage и решения бюджетной политики.
