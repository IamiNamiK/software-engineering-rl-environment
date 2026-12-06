# platform-stack

API plus worker backed by Postgres and Redis.

```bash
cp .env.example .env
docker compose up --build
curl http://127.0.0.1:8000/healthz
```

The API requires `DATABASE_URL` and `REDIS_URL`; see `api/config.py`.
