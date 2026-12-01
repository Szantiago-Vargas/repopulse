# syntax=docker/dockerfile:1
# RepoPulse backend API & agent orchestrator (FastAPI + async SQLAlchemy + pgvector).
# Build context = repository root.
#   docker build -f backend/Dockerfile -t repopulse-backend .

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Runtime dependencies (not installing the package itself; source is mounted/copied).
RUN pip install --no-cache-dir \
    "fastapi>=0.115" \
    "uvicorn[standard]>=0.30" \
    "sqlalchemy[asyncio]>=2.0" \
    "alembic>=1.13" \
    "asyncpg>=0.29" \
    "aiosqlite>=0.20" \
    "pydantic>=2.7" \
    "pydantic-settings>=2.3" \
    "pgvector>=0.3" \
    "httpx>=0.27" \
    "python-dotenv>=1.0" \
    "grpcio>=1.60" \
    "protobuf>=4.25"

# Source + protobuf stubs + migrations + evaluation package.
COPY backend/app ./app
COPY backend/eval ./eval
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./alembic.ini
COPY backend/docker-entrypoint.sh ./docker-entrypoint.sh

# Non-root user.
RUN chmod +x /app/docker-entrypoint.sh \
    && useradd --system --create-home --shell /bin/false app \
    && chown -R app:app /app
USER app

EXPOSE 8000

ENTRYPOINT ["/app/docker-entrypoint.sh"]
