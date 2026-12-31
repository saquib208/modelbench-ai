#!/usr/bin/env bash
set -euo pipefail
for name in backend frontend; do
  pidfile="/tmp/modelbench-$name.pid"
  if [ -f "$pidfile" ]; then
    kill "$(cat "$pidfile")" 2>/dev/null || true
    rm -f "$pidfile"
    echo "Stopped $name"
  fi
done
# fallback by port
lsof -ti tcp:8001 | xargs kill -9 2>/dev/null || true
lsof -ti tcp:3000 | xargs kill -9 2>/dev/null || true
echo "Done."
