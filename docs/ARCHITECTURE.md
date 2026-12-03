# SmartRoad AI — Architecture

## 1. System overview

```
 ┌──────────────────────┐        HTTPS/JSON         ┌───────────────────────────┐
 │  frontend (React PWA)│ ────────────────────────▶ │  backend (FastAPI)        │
 │  citizen / admin /   │ ◀──────────────────────── │  auth · RBAC · reports    │
 │  super-admin UIs     │   signed media URLs       │  maintenance · analytics  │
 └──────────────────────┘                           │  geo queries · audit      │
                                                    └──────┬─────────┬──────────┘
                                                           │         │ multipart (image / video)
                                         SQLAlchemy        │         ▼
                                    ┌──────────────────────▼──┐  ┌──────────────────────────┐
                                    │ PostgreSQL 16 + PostGIS │  │ ai-service (FastAPI)      │
                                    │ reports, detections,    │  │ ONNX Runtime / Ultralytics│
                                    │ tasks, audit, models    │  │ YOLO detect · tracking    │
                                    └─────────────────────────┘  │ frame dedupe · annotation │
                                                                 └──────────────────────────┘
                                    ┌─────────────────────────┐
                                    │ Media storage            │  local disk (dev) or
                                    │ (images, video, frames)  │  Supabase Storage (prod)
                                    └─────────────────────────┘
 Offline / Colab: ai-service/training  → RDD2022 prep → YOLO train → evaluate → ONNX export → register
```

* **frontend** never talks to the AI service or storage directly. Every media URL it receives is a
  short-lived HMAC-signed URL (local storage) or a Supabase signed URL.
* **backend** owns all business state. AI processing runs as a background task after the upload
  request returns, so citizens get an immediate report reference.
* **ai-service** is stateless and independently deployable (own Dockerfile, own tests). It holds no
  database credentials. When no trained model is configured it runs in **demo mode** and returns
  *zero* detections with `mode: "demo"` — it never invents boxes.

## 2. Report lifecycle

```
submitted ─▶ ai_processing ─▶ under_review ─▶ verified ─▶ assigned ─▶ in_progress ─▶ repaired
    │                              │             │           │             │
    └──────────────▶ rejected ◀────┴─────────────┴───────────┘             └─▶ (repair rejected → in_progress)
```

Every transition is written to `report_status_history` (who, when, from, to, note) and to
`audit_logs`. Allowed transitions live in `backend/app/core/constants.py`.

Maintenance tasks have their own status (`pending → in_progress → completed → verified`) and
drive report status: assigning a task sets the report to `assigned`, the first progress update sets
`in_progress`, and an admin's repair verification sets `repaired` (or re-opens the task).

## 3. AI pipeline

1. Upload validated (magic bytes, size, pixel count) → stored → SHA-256 + 64-bit pHash computed.
2. Background task sends the image to `ai-service /v1/detect`.
3. ai-service letterboxes to model input size, runs YOLO (ONNX Runtime by default), decodes,
   applies class-aware NMS, computes per-box visual features (dark-pixel ratio, edge density),
   draws an annotated JPEG.
4. Backend maps model class names → `damage_categories`, stores detections, the annotated image,
   runs the **severity engine**, **duplicate detection** and the **inspection summary**.
5. Video: frames sampled at a configurable rate, near-identical frames skipped with dHash, detections
   linked across frames by an IoU tracker, each track consolidated into one damage with its best
   frame, its timestamp, and (if a GPS track was uploaded) an interpolated coordinate.

### Severity engine (configurable, explainable)

Stored in `system_config["severity"]` and editable by the super admin.

```
per-detection score = 100 × category_weight × (0.5 + 0.5 × area_factor) × confidence × visual_factor
area_factor         = min(1, box_area_ratio / large_area_ratio)
visual_factor       = 1 + visual_weight × (edge_density + dark_ratio)/2       (bounded)
report score        = max(per-detection) + min(count_bonus_cap, count_bonus × (n − 1))
level               = critical ≥ 75 · high ≥ 55 · medium ≥ 30 · low otherwise
```

The API returns every factor used, so the UI can show *why* a level was chosen. Severity is an
**inspection-priority estimate**, not a physical measurement (no depth or real-world area).

### Duplicate detection

Candidates: non-rejected reports within `duplicate_radius_m` (PostGIS `ST_DWithin`) in the last
`duplicate_window_days`. Score = 0.45·proximity + 0.35·image similarity (pHash Hamming) +
0.20·category overlap (Jaccard). Suggestions ≥ 0.6 are stored in `duplicate_reports` for an admin
to confirm or dismiss — nothing is auto-merged.

### Predictive maintenance (heuristic, not a trained forecaster)

Groups history by road (or ~110 m grid cell when no road is matched), and reports report counts,
repeat damage after a repair, a monthly trend slope and a priority rank. The response carries a
`data_sufficiency` block; trend values are withheld until there are ≥ 6 months of history.

## 4. Database design

All tables are created by Alembic (`backend/alembic/versions`). PostGIS-only parts
(extension, generated `geography` columns, GiST indexes) are applied only on PostgreSQL;
the same migration runs on SQLite for fast local tests.

| Table | Purpose | Key columns / indexes |
|---|---|---|
| `roles`, `permissions`, `role_permissions` | RBAC | unique `name` / `code` |
| `users` | accounts | unique `email`, FK role, department, city |
| `cities` | served cities | centre lat/lon, `radius_km` used for routing |
| `departments` | road departments per city | FK city |
| `roads` | road segments (OSM import) | `geom geography(LineString)` + GiST (PG) |
| `maintenance_teams`, `team_members` | inspection / repair crews | FK department |
| `damage_categories` | pothole, cracks… | unique `code`, `severity_weight`, `model_aliases` |
| `damage_reports` | the report | unique `reference`, idx status, severity, created_at, city, department, `is_demo` |
| `report_locations` | 1:1 location | lat/lon idx, generated `geom geography(Point)` + GiST (PG) |
| `report_media` | images, video, annotated, before/after | idx report, `phash`, `sha256` |
| `damage_detections` | boxes + confidence | idx report, category; `source` = model / manual / demo_seed |
| `report_status_history` | full status audit | idx report |
| `duplicate_reports` | suggestions | unique (report, duplicate_of) |
| `maintenance_tasks`, `maintenance_updates` | repair work | idx status, team, due date |
| `model_versions`, `model_evaluations` | model registry & metrics | unique (name, version) |
| `notifications` | in-app notifications | idx (user, is_read) |
| `audit_logs` | security / admin audit | idx created_at, actor, entity |
| `system_config` | JSON settings (severity, duplicates) | PK `key` |

## 5. Security

* JWT (HS256) access + refresh tokens, bcrypt password hashing (SHA-256 pre-hash to avoid the
  72-byte truncation), role → permission mapping checked per endpoint, department scoping for
  department admins.
* Upload validation by magic bytes + Pillow decode, size and pixel limits, video duration and
  frame limits enforced in the AI service.
* In-memory sliding-window rate limits on login, report submission, anonymous reports and live
  inference (use a shared store such as Redis when running multiple backend replicas).
* Anonymous reports: feature flag, stricter per-IP limit, honeypot field, salted IP hash stored
  for abuse investigation, tracking token stored only as a hash.
* Structured JSON errors and logs with request IDs, audit log for every admin action.

## 6. Folder structure

```
yolo/
├── backend/            FastAPI app, Alembic migrations, seed script, pytest suite
│   ├── app/{core,db,models,schemas,services,api/v1,scripts}
│   ├── alembic/
│   └── tests/
├── ai-service/         inference API (ONNX / Ultralytics), video pipeline, tests
│   ├── app/
│   ├── training/       RDD2022 prep, merge, train, evaluate, export, register, Colab notebook
│   ├── annotation/     Label Studio config + annotation guide
│   └── tests/
├── frontend/           React + TS + Vite PWA
│   └── src/{api,app,components,features,hooks,layouts,pages,theme,utils}
├── docs/               architecture, deployment, training, licensing
├── docker-compose.yml
└── .github/workflows/ci.yml
```
