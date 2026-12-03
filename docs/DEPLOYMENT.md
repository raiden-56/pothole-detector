# Deployment

## Docker Compose (single host)

```bash
cp .env.example .env        # fill in secrets (see below)
docker compose up -d --build
```

| Service | Port | Health |
|---|---|---|
| frontend (nginx, proxies `/api` → backend) | 8080 | `GET /` |
| backend (FastAPI, runs `alembic upgrade head` + seed on start) | 8000 | `/health/live`, `/health/ready` (DB + AI status), `/metrics` |
| ai-service | 8001 | `/health`, `/v1/model` |
| db (PostgreSQL 16 + PostGIS 3.4) | 5432 | `pg_isready` |

Production checklist:

1. `ENVIRONMENT=production` — the backend refuses to start with weak `JWT_SECRET`, `MEDIA_URL_SECRET`,
   `IP_HASH_SALT` (generate with `python -c "import secrets;print(secrets.token_urlsafe(48))"`).
2. Set `SEED_SUPER_ADMIN_PASSWORD` for the first start (or read the generated one from the backend log),
   then change it in the UI. Keep `SEED_DEMO=0`.
3. Put TLS in front (Caddy / Traefik / a cloud load balancer). Camera and geolocation APIs only work on HTTPS.
4. Set `PUBLIC_BASE_URL` to the public origin so signed media URLs resolve.
5. Set `AI_SERVICE_API_KEY` (shared by backend and ai-service) and do not expose port 8001 publicly.
6. Use a production tile provider (`VITE_MAP_TILE_URL`, build arg) — see `docs/LICENSES.md`.
7. Storage: local volume `media`, or `STORAGE_BACKEND=supabase` with `SUPABASE_URL` / `SUPABASE_SERVICE_KEY`
   (service-role key stays on the server; create a **private** bucket `smartroad-media`).
8. Backups: `pg_dump` the database and snapshot the media volume / bucket.
9. Rate limits are in-process: run one backend process per container or move counters to Redis
   before scaling horizontally.

## AI inference independently

The AI service is stateless and can run on a separate GPU/CPU host:

```bash
docker build -t smartroad-ai ./ai-service
docker run -p 8001:8001 -v $PWD/models:/models -e MODEL_PATH=/models/smartroad.onnx -e API_KEY=... smartroad-ai
```

Point the backend at it with `AI_SERVICE_URL`. For GPU inference install `onnxruntime-gpu` in the image;
the service picks `CUDAExecutionProvider` automatically.

## Logging & monitoring

* Backend and AI service log JSON lines to stdout (request id, path, status, latency).
* `x-request-id` is returned on every response and included in error bodies and audit logs.
* `/metrics` exposes Prometheus-format request counters and latency sums.
* `/health/ready` returns 503 when the database is unreachable; AI outages are reported but not fatal
  (reports are accepted and marked `unavailable` for manual review).

## CI/CD

`.github/workflows/ci.yml` runs backend tests on SQLite **and** on PostGIS, AI-service tests, frontend
type-check / unit tests / build, then builds all images and smoke-tests the composed stack. Add a deploy
job (push images to a registry, `docker compose pull && up -d` on the host) once you have a target.

## Database migrations

```bash
cd backend
alembic upgrade head                      # apply
alembic revision --autogenerate -m "..."  # after changing models (review PostGIS bits by hand)
```
