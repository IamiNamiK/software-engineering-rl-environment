# inventory-api

Small inventory service used by the platform team.

```bash
python app.py
curl http://127.0.0.1:8000/healthz
```

Configuration is read from environment variables (`APP_VERSION`, `PORT`).

## Image

```bash
docker build -t inventory-api .
docker run --rm -p 8000:8000 inventory-api
```
