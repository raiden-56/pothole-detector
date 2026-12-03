#!/bin/sh
set -e
# Apply migrations and reference data on start (idempotent).
alembic upgrade head
python -m app.scripts.seed
exec "$@"
