#!/bin/sh
# RepoPulse backend entrypoint.
#
# Ensures the database schema is up to date, then starts the API server.
# `set -e` aborts container startup if `alembic upgrade head` fails.
# No secrets are hardcoded; DATABASE_URL etc. come from the environment.

set -e

echo "[entrypoint] running: alembic upgrade head"
alembic upgrade head

echo "[entrypoint] starting: uvicorn app.main:app"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
