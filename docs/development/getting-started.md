# Быстрый старт

Локальная инфраструктура поднимается из корня репозитория. Порты по умолчанию изолированы от Media Service: Postgres `5436`, Redis `6382`, RabbitMQ `5673` (UI `15673`; для интеграции с локальным `dio.media.srv` укажите общий брокер в `.env`), Temporal `7234`, Temporal UI `8089`.

```powershell
Copy-Item .env.example .env
docker compose up -d
```

Миграции и HTTP / WebSocket API запускаются из `media-intelligence.back`:

```powershell
cd media-intelligence.back
Copy-Item .env.example .env
uv run alembic upgrade head
uv run uvicorn src.api:app --reload
```

Фоновые процессы запускаются из той же директории `media-intelligence.back`:

```powershell
# 1. Outbox relay (LISTEN/NOTIFY PostgreSQL -> старт Temporal workflows и публикация PublicEvent в dios.events)
uv run python -m src.bootstrap.outbox

# 2. FastStream консьюмер событий dio.media.srv (или: uv run faststream run src.consumers:app)
uv run python -m src.bootstrap.broker

# 3. Temporal воркер подготовки записей
uv run python -m src.bootstrap.workers preparation
```
