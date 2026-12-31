FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast, reproducible dependency installation.
RUN pip install --no-cache-dir uv==0.12.23

# Install the exact versions from the workspace lockfile (root uv.lock).
COPY pyproject.toml uv.lock /app/
COPY backend/pyproject.toml backend/README.md /app/backend/
COPY backend/src /app/backend/src
COPY backend/alembic.ini /app/backend/alembic.ini
COPY backend/alembic /app/backend/alembic

RUN uv export --frozen --no-dev --no-hashes --package modelbench-ai \
      --output-file /tmp/requirements.txt \
    && uv pip install --system -r /tmp/requirements.txt

RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

WORKDIR /app/backend
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["sh", "-c", "curl -fsS \"http://127.0.0.1:${PORT:-8000}/api/v1/health\" || exit 1"]

# Run idempotent migrations on boot so free single-instance hosts (Render) and
# Compose both start with the current schema; honour the host-assigned PORT.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn modelbench.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
