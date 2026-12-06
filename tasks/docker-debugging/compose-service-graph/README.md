# Repair a Compose service graph

`docker-compose.yml` describes a small platform: an API, a background worker, Postgres,
and Redis. It starts, but the API cannot reach the database, credentials are hard-coded,
the worker races the database, Postgres data is lost between runs, and the database is
published on the host network.

Fix `docker-compose.yml` only. `api/config.py` defines the environment contract and
**must not be modified**; the same applies to the service source files.

## Requirements

1. Services are named `api`, `worker`, `db`, and `cache`.
2. Images are pinned to a minor version: `postgres:16.<patch>` and `redis:7.<patch>`.
   Never use `latest`.
3. `db` reads `POSTGRES_PASSWORD` from the environment with a required-value guard, for
   example `${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set}`. No literal passwords.
4. `db` has a health check that runs `pg_isready`, and `cache` has one that runs
   `redis-cli ping`.
5. `api` and `worker` gate on service health: `depends_on` uses the mapping form with
   `condition: service_healthy` for both `db` and `cache`.
6. Service discovery uses Compose DNS names, never `localhost`:
   - `DATABASE_URL` points at the `db` service and embeds `${POSTGRES_PASSWORD}`;
   - `REDIS_URL` points at the `cache` service.
7. `worker` receives the same required environment variables as `api`. The authoritative
   list is `REQUIRED_ENV` in `api/config.py`.
8. `db` must not publish port 5432 to the host. `api` keeps `8000:8000`.
9. Postgres data uses a named volume `pgdata` mounted at
   `/var/lib/postgresql/data`, declared in the top-level `volumes` section.
10. `api` and `worker` use `restart: unless-stopped`.
11. `.env.example` documents `POSTGRES_PASSWORD` (and keep `APP_VERSION`).

The hidden suite parses the YAML statically; it does not start containers.
