# Media Intelligence

Сервис анализа аудио- и видеозаписей в экосистеме DIOS.

## Локальный запуск

```powershell
Copy-Item .env.example .env
docker compose up -d
cd media-intelligence.back
Copy-Item .env.example .env
uv run alembic upgrade head
uv run uvicorn src.api:app --reload
uv run python -m src.bootstrap.preparation_worker
```

Compose поднимает Postgres на `5436` и Temporal на `7234` (UI: `8089`). API и Temporal worker подготовки запускаются отдельными процессами.

Подробности: [docs/development/getting-started.md](docs/development/getting-started.md).
