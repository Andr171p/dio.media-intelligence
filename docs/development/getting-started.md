# Быстрый старт

Локальная инфраструктура поднимается из корня репозитория. Порты изолированы от Media Service: Postgres `5436`, Temporal `7234`, Temporal UI `8089`.

```powershell
Copy-Item .env.example .env
docker compose up -d
```

Миграции и API запускаются из `media-intelligence.back`:

```powershell
cd media-intelligence.back
Copy-Item .env.example .env
uv run alembic upgrade head
uv run uvicorn src.api:app --reload
```

Воркер подготовки запускается отдельно из той же директории. Без него `POST /preparations` поставит запись в `processing`, но импорт Timeline не начнётся:

```powershell
uv run python -m src.bootstrap.preparation_worker
```
