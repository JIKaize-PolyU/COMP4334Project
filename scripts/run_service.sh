#!/usr/bin/env bash
# Launch the local detection service (127.0.0.1:8000).
#
# Every launch is a clean restart: any process still listening on the port
# (e.g. an instance left running in another terminal) is terminated first, so
# the "address already in use" bind error cannot happen.
#
# Overrides: PORT=<n> for another port, NO_KILL=1 to skip the port cleanup,
#            PYTHON_BIN=<path> for another interpreter.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -x .venv/bin/python ]; then
  PYTHON_BIN="${PYTHON_BIN:-.venv/bin/python}"
else
  PYTHON_BIN="${PYTHON_BIN:-python}"
fi
PORT="${PORT:-8000}"
NO_KILL="${NO_KILL:-0}"

# PIDs of processes LISTENING on $PORT (established client connections to the
# service are deliberately not matched, only stale servers are).
port_listeners() {
  lsof -nP -tiTCP:"$PORT" -sTCP:LISTEN 2>/dev/null || true
}

describe_listeners() {
  local pid
  for pid in $(port_listeners); do
    echo "  PID $pid  $(ps -p "$pid" -o command= 2>/dev/null || echo "<unknown command>")"
  done
}

# Poll until nothing listens on $PORT, at most $1 * 0.2s (uvicorn releases the
# socket in well under a second, so the first wait is only a safety margin).
wait_until_free() {
  local max_attempts="$1" attempt=0
  while [ -n "$(port_listeners)" ] && [ "$attempt" -lt "$max_attempts" ]; do
    sleep 0.2
    attempt=$((attempt + 1))
  done
}

free_port() {
  [ -z "$(port_listeners)" ] && return 0

  echo "Port $PORT is already in use by:"
  describe_listeners
  echo "Stopping the leftover process(es) before starting..."

  # shellcheck disable=SC2046  # word splitting is intended: one PID per argument
  kill $(port_listeners) 2>/dev/null || true
  wait_until_free 15

  if [ -n "$(port_listeners)" ]; then
    echo "Still listening after SIGTERM, escalating to SIGKILL..."
    # shellcheck disable=SC2046
    kill -9 $(port_listeners) 2>/dev/null || true
    wait_until_free 10
  fi

  if [ -n "$(port_listeners)" ]; then
    echo "ERROR: port $PORT is still occupied by:" >&2
    describe_listeners >&2
    echo "Kill the process manually (or start on another port with PORT=<n>)." >&2
    exit 1
  fi

  echo "Port $PORT released."
}

if [ "$NO_KILL" != "1" ]; then
  if command -v lsof >/dev/null 2>&1; then
    free_port
  else
    echo "Warning: lsof not found; skipping port cleanup on $PORT." >&2
  fi
fi

echo "Starting detection service on http://127.0.0.1:$PORT (Ctrl+C to stop)"
echo "Admin page: http://127.0.0.1:$PORT/admin"
exec "$PYTHON_BIN" -m service.main
