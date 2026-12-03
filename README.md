# SmartRoad AI

Road-damage reporting and maintenance management: a citizen photographs a pothole, a YOLO model
detects damage, GPS locates it, the road department verifies it, assigns a crew, and closes it with
before/after photos — tracked on a map the whole way.

```
frontend (React PWA) ──▶ backend (FastAPI, PostgreSQL+PostGIS) ──▶ ai-service (YOLO via ONNX Runtime)
```

**Honest AI.** No model weights are bundled. Until you train one (docs/TRAINING.md) the AI service runs
in **demo mode**: reports are accepted, clearly labelled "AI demo mode — no detections produced", and
reviewed manually. Seeded demo data is flagged `is_demo`, shown with a DEMO chip and excluded from
analytics unless you opt in. Severity is an inspection-priority estimate, never a physical measurement.

| | |
|---|---|
| Architecture & database design | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Model training (RDD2022 → YOLO → ONNX) | [docs/TRAINING.md](docs/TRAINING.md) · [Colab notebook](ai-service/training/SmartRoad_Training.ipynb) |
| Deployment, monitoring, CI/CD | [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) |
| Licences (read before deploying — Ultralytics is AGPL-3.0) | [docs/LICENSES.md](docs/LICENSES.md) |
| API docs (running backend) | http://localhost:8000/docs |

## Features

**Citizen** — register/login, photo upload or in-browser camera capture, GPS (or map pin, or photo EXIF),
video upload, live camera detection with bounding-box overlay, drive recording with a GPS track, AI
result with severity explanation, nearby damage map, status timeline, in-app notifications, anonymous
reporting with a private tracking link (rate-limited, honeypot).

**Department admin** — dashboard (trend, severity, damage types, overdue tasks, repair time), report
queue with filters and CSV/GeoJSON export, detection verification / relabel / manual boxes, duplicate
suggestions (GPS + pHash + category), re-run AI, markers + heatmap map, road-level stats (PostGIS),
maintenance tasks with deadlines, before/after photos and repair verification, teams, predictive
maintenance hotspots (heuristic, with data-sufficiency flags).

**Super admin** — system analytics, cities, departments, users & admin accounts, role-permission matrix,
damage categories (severity weights, model aliases), JSON system config (severity engine, duplicates,
anonymous reporting), model registry with test-set metrics and per-class AP, live AI-service status,
export of admin-verified annotations as a YOLO dataset, audit logs.

## Quick start — Docker

```bash
cp .env.example .env            # set SEED_DEMO=1 to get demo users/reports
docker compose up -d --build
```

Open http://localhost:8080. The super admin is `superadmin@smartroad.local`; its password is
`SEED_SUPER_ADMIN_PASSWORD`, or printed in `docker compose logs backend` if left empty.
With `SEED_DEMO=1`: `admin@demo.smartroad.local / DemoAdmin123`, `citizen@demo.smartroad.local / DemoCitizen123`.

## Local development (no Docker, no paid services)

Requires Python 3.11 and Node 20+. Commands below are PowerShell; on macOS/Linux use `.venv/bin/…`.

**Backend** (SQLite for zero setup; use PostGIS for spatial road snapping)

```powershell
cd backend
py -3.11 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
copy .env.example .env          # then set DATABASE_URL=sqlite:///./smartroad-dev.db for SQLite
.venv\Scripts\alembic upgrade head
.venv\Scripts\python -m app.scripts.seed --demo
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

**AI service** (demo mode until `MODEL_PATH` points at a trained `.onnx`)

```powershell
cd ai-service
py -3.11 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\uvicorn app.main:app --port 8001
```

**Frontend**

```powershell
cd frontend
npm install
npm run dev                     # http://localhost:5173 (proxies /api to :8000)
```

To use PostGIS locally instead of SQLite: `docker compose up -d db` and keep the default
`DATABASE_URL` from `.env.example`.

## Training a model

See [docs/TRAINING.md](docs/TRAINING.md). In short:

```bash
python training/prepare_rdd2022.py --rdd-root /data/RDD2022 --out datasets/smartroad --countries India Japan Czech
python training/train.py --data datasets/smartroad/data.yaml --model yolov8s.pt --epochs 100
python training/evaluate.py --weights runs/smartroad/train/weights/best.pt --data datasets/smartroad/data.yaml
python training/export_onnx.py --weights runs/smartroad/train/weights/best.pt --out models/smartroad.onnx
```

Then set `MODEL_PATH=models/smartroad.onnx` for the AI service and register the version with
`training/register_model.py`.

## Tests

| Suite | Command | Covers |
|---|---|---|
| Backend (82 tests) | `cd backend; .venv\Scripts\pytest` | auth, RBAC & department scoping, uploads & signed media, AI pipeline (demo / model / unavailable), video reports, severity, duplicates, maintenance workflow, geo & analytics, admin, rate limits, migration ↔ model drift |
| AI service (24 + 1 gated) | `cd ai-service; .venv\Scripts\pytest` | letterbox/decode/NMS, real ONNX graph end-to-end, API, video tracking & dedupe, GPS interpolation, mAP metrics, dataset prep; gated test evaluates a trained model on the held-out split |
| Frontend (21 tests) | `cd frontend; npm test` | components, route guards, login flow, token refresh, upload validation |
| End-to-end | `cd frontend; npx playwright install; npm run e2e` | full citizen → admin → repair journey against a running, demo-seeded stack |

CI (`.github/workflows/ci.yml`) also runs the backend suite on PostgreSQL + PostGIS and smoke-tests the composed stack.

## Project layout

```
backend/     FastAPI app (app/api, models, services), Alembic, seed + OSM road import scripts, tests
ai-service/  inference API (app/), training/ (RDD2022 prep, train, evaluate, export, register, Colab), annotation/
frontend/    React + TypeScript + Vite PWA (src/pages by role, src/components, src/api)
docs/        architecture, training, deployment, licences
```
