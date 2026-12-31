#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8001}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"

# Start postgres container if present
if command -v docker >/dev/null 2>&1; then
  if ! docker ps --format '{{.Names}}' | grep -q '^modelbench-pg$'; then
    docker start modelbench-pg >/dev/null 2>&1 || docker run -d --name modelbench-pg \
      -e POSTGRES_PASSWORD=modelbench -e POSTGRES_USER=modelbench -e POSTGRES_DB=modelbench \
      -p 54329:5432 postgres:16-alpine >/dev/null
    echo "Started postgres (modelbench-pg)"
  fi
fi

# Backend
cd "$ROOT/backend"
if [ -f .env ]; then
  set -a; source .env; set +a
fi
export MODELBENCH_DATABASE_URL="${MODELBENCH_DATABASE_URL:-postgresql+asyncpg://modelbench:modelbench@127.0.0.1:54329/modelbench}"
export MODELBENCH_CORS_ORIGINS="${MODELBENCH_CORS_ORIGINS:-[\"http://localhost:3000\",\"http://127.0.0.1:3000\"]}"
export MODELBENCH_LOG_JSON="${MODELBENCH_LOG_JSON:-false}"
lsof -ti tcp:$BACKEND_PORT | xargs kill -9 2>/dev/null || true
nohup ../.venv/bin/uvicorn modelbench.main:app --host 127.0.0.1 --port "$BACKEND_PORT" > /tmp/modelbench-backend.log 2>&1 & echo $! > /tmp/modelbench-backend.pid
echo "Backend started on http://127.0.0.1:$BACKEND_PORT (pid $(cat /tmp/modelbench-backend.pid))"

# Frontend
cd "$ROOT/frontend"
lsof -ti tcp:$FRONTEND_PORT | xargs kill -9 2>/dev/null || true
MODELBENCH_API_ORIGIN="http://127.0.0.1:$BACKEND_PORT" nohup npm run dev -- --port "$FRONTEND_PORT" > /tmp/modelbench-frontend.log 2>&1 & echo $! > /tmp/modelbench-frontend.pid
echo "Frontend starting on http://localhost:$FRONTEND_PORT (pid $(cat /tmp/modelbench-frontend.pid))"
echo "Logs: /tmp/modelbench-backend.log /tmp/modelbench-frontend.log"
