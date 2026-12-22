#!/bin/sh
set -eu

echo "Running Alembic migrations..."
alembic upgrade head

echo "Running idempotent seed script..."
python seeds/seed.py

echo "Starting FastAPI server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
