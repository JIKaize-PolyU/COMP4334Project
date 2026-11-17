#!/usr/bin/env bash
# One-command dev stack: detection service (127.0.0.1:8000) + demo site (:8080).
#
# Both processes run in the foreground of this shell, so a single Ctrl+C stops
# the pair. Relaunching is safe: if a healthy service already answers on the
# port it is reused instead of being killed and restarted (on Windows the
# "kill the leftover" trick from run_service.sh often fails with access
# denied, and killing a working server is pointless anyway).
#
# The demo site is pure static files, so it never claims a port by force: if
# DEMO_PORT is held by an unrelated program (Steam's CEF debug port uses 8080
# on some machines) it moves to the next free port and says so.
#
# Overrides:
#   PORT=<n>        detection service port      (default 8000)
#   DEMO_PORT=<n>   demo site port              (default 8080, may shift)
#   PYTHON_BIN=<p>  interpreter                 (default: `python` on PATH)
#   RESTART=1       replace listeners instead of reusing a running service
#   NO_KILL=1       never touch a foreign listener on the service port
#   NO_DEMO=1       start only the detection service
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON_BIN="${PYTHON_BIN:-python}"
PORT="${PORT:-8000}"
DEMO_PORT="${DEMO_PORT:-8080}"
RESTART="${RESTART:-0}"
NO_KILL="${NO_KILL:-0}"
NO_DEMO="${NO_DEMO:-0}"
DEMO_ROOT="examples/demo_site"

SERVICE_PID=""
DEMO_PID=""

is_windows() {
  case "$(uname -s 2>/dev/null || echo unknown)" in
    MINGW* | MSYS* | CYGWIN*) return 0 ;;
    *) return 1 ;;
  esac
}

# PIDs of processes LISTENING on $1. Established client connections are
# deliberately not matched: only a stale server is worth killing.
port_listeners() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    lsof -nP -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true
  elif is_windows; then
    # netstat columns: Proto  Local  Foreign  State  PID
    netstat -ano 2>/dev/null | awk -v suffix=":$port" '
      $1 == "TCP" && $4 == "LISTENING" &&
      substr($2, length($2) - length(suffix) + 1) == suffix { print $5 }
    ' | sort -u
  fi
}

describe_listeners() {
  local pid
  for pid in $(port_listeners "$1"); do
    echo "  PID $pid  $(ps -p "$pid" -o command= 2>/dev/null || echo "<unknown command>")"
  done
}

wait_until_free() {
  local port="$1" max_attempts="$2" attempt=0
  while [ -n "$(port_listeners "$port")" ] && [ "$attempt" -lt "$max_attempts" ]; do
    sleep 0.2
    attempt=$((attempt + 1))
  done
}

# SIGTERM first, then force. On Windows a PID taken from netstat is a native
# PID, so `kill` alone is not enough -- taskkill is the fallback.
signal_listeners() {
  local port="$1" force="$2" pid
  for pid in $(port_listeners "$port"); do
    if [ "$force" = "1" ]; then
      if is_windows; then
        MSYS_NO_PATHCONV=1 taskkill /F /PID "$pid" >/dev/null 2>&1 || true
      else
        kill -9 "$pid" 2>/dev/null || true
      fi
    else
      kill "$pid" 2>/dev/null || true
    fi
  done
}

free_port() {
  local port="$1" label="$2"

  [ -z "$(port_listeners "$port")" ] && return 0

  echo "Port $port ($label) is already in use by:"
  describe_listeners "$port"
  echo "Stopping the leftover process(es)..."
  signal_listeners "$port" 0
  wait_until_free "$port" 15

  if [ -n "$(port_listeners "$port")" ]; then
    echo "Still listening, forcing termination..."
    signal_listeners "$port" 1
    wait_until_free "$port" 10
  fi

  if [ -n "$(port_listeners "$port")" ]; then
    echo "ERROR: port $port is still occupied by:" >&2
    describe_listeners "$port" >&2
    echo "Close that terminal (or kill the PID with administrator rights)," >&2
    echo "or use another port: PORT=<n> DEMO_PORT=<n> bash scripts/dev_up.sh" >&2
    exit 1
  fi

  echo "Port $port released."
}

# Poll $1 until it answers 2xx, at most $2 * 0.5s.
wait_http() {
  local url="$1" max_attempts="$2" attempt=0
  while [ "$attempt" -lt "$max_attempts" ]; do
    if command -v curl >/dev/null 2>&1; then
      curl -fsS -o /dev/null --max-time 2 "$url" 2>/dev/null && return 0
    else
      "$PYTHON_BIN" - "$url" <<'PY' 2>/dev/null && return 0
import sys, urllib.request
urllib.request.urlopen(sys.argv[1], timeout=2).read()
PY
    fi
    sleep 0.5
    attempt=$((attempt + 1))
  done
  return 1
}

# True when the detection service (not just any HTTP server) answers on $PORT.
service_ready() {
  wait_http "http://127.0.0.1:$PORT/api/v1/health" 1
}

# True when *this* demo site answers on $1. The marker matters: port 8080 is
# also used by other local tools (Steam's CEF debug port, for one), and those
# must never be mistaken for the demo site -- nor terminated.
demo_ready() {
  local port="$1"
  if command -v curl >/dev/null 2>&1; then
    curl -fsS --max-time 2 "http://127.0.0.1:$port/index.html" 2>/dev/null |
      grep -q "OctoBank" && return 0
    return 1
  fi
  "$PYTHON_BIN" - "$port" <<'PY' 2>/dev/null
import sys, urllib.request
url = f"http://127.0.0.1:{sys.argv[1]}/index.html"
body = urllib.request.urlopen(url, timeout=2).read().decode("utf-8", "ignore")
sys.exit(0 if "OctoBank" in body else 1)
PY
}

# Decide where the demo site lives. Scans [$1, $1+9] and echoes
# "reuse <port>" when our own copy already runs there, or "start <port>" for
# the first free port. The demo site is read-only static content, so it never
# claims a busy port by force: an unrelated listener just pushes it upwards.
locate_demo_site() {
  local port="$1" last=$(( $1 + 9 ))
  while [ "$port" -le "$last" ]; do
    if demo_ready "$port"; then
      echo "reuse $port"
      return 0
    fi
    if [ -z "$(port_listeners "$port")" ]; then
      echo "start $port"
      return 0
    fi
    port=$((port + 1))
  done
  return 1
}

cleanup() {
  local status=$?
  trap - INT TERM EXIT
  echo
  echo "Shutting down..."

  if [ -n "$DEMO_PID" ] && kill -0 "$DEMO_PID" 2>/dev/null; then
    kill "$DEMO_PID" 2>/dev/null || true
  fi
  if [ -n "$SERVICE_PID" ] && kill -0 "$SERVICE_PID" 2>/dev/null; then
    kill "$SERVICE_PID" 2>/dev/null || true
  fi

  # Only reclaim ports this script started; a reused service belongs to the
  # terminal that launched it and must keep running.
  if [ -n "$SERVICE_PID" ]; then
    wait_until_free "$PORT" 10
    if [ -n "$(port_listeners "$PORT")" ]; then
      signal_listeners "$PORT" 1
      wait_until_free "$PORT" 10
    fi
  fi
  if [ -n "$DEMO_PID" ]; then
    wait_until_free "$DEMO_PORT" 5
    if [ -n "$(port_listeners "$DEMO_PORT")" ]; then
      signal_listeners "$DEMO_PORT" 1
      wait_until_free "$DEMO_PORT" 5
    fi
  fi

  wait 2>/dev/null || true
  echo "Stopped."
  exit "$status"
}
trap cleanup INT TERM EXIT

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1 && [ ! -x "$PYTHON_BIN" ]; then
  echo "ERROR: interpreter '$PYTHON_BIN' not found." >&2
  echo "Activate the virtualenv first (source .venv/Scripts/activate) or set PYTHON_BIN=<path>." >&2
  exit 1
fi

# --- detection service ------------------------------------------------------
if [ "$RESTART" != "1" ] && service_ready; then
  echo "Detection service already running on port $PORT -- reusing it (RESTART=1 to replace)."
else
  if [ "$NO_KILL" = "1" ] && [ -n "$(port_listeners "$PORT")" ]; then
    echo "ERROR: port $PORT is busy and NO_KILL=1." >&2
    describe_listeners "$PORT" >&2
    exit 1
  fi
  free_port "$PORT" "detection service"

  echo
  NO_KILL=1 PORT="$PORT" PYTHON_BIN="$PYTHON_BIN" bash scripts/run_service.sh &
  SERVICE_PID=$!

  if ! wait_http "http://127.0.0.1:$PORT/api/v1/health" 40; then
    echo "ERROR: the detection service did not become ready on port $PORT." >&2
    echo "Scroll up for the uvicorn traceback (stale listener or missing dependency)." >&2
    exit 1
  fi
fi

# --- demo site --------------------------------------------------------------
# The demo site never terminates a foreign listener: it reuses its own running
# copy, and otherwise takes the first free port from DEMO_PORT upwards.
if [ "$NO_DEMO" != "1" ]; then
  wanted="$DEMO_PORT"
  if ! decision="$(locate_demo_site "$wanted")"; then
    echo "ERROR: no usable port in $wanted..$((wanted + 9)) for the demo site." >&2
    echo "Pick one explicitly: DEMO_PORT=<n> bash scripts/dev_up.sh" >&2
    exit 1
  fi
  action="${decision%% *}"
  DEMO_PORT="${decision##* }"

  if [ "$action" = "reuse" ]; then
    if [ "$RESTART" = "1" ]; then
      echo "Replacing the demo site on port $DEMO_PORT ..."
      free_port "$DEMO_PORT" "demo site"
      action="start"
    else
      echo "Demo site already running on port $DEMO_PORT -- reusing it (RESTART=1 to replace)."
    fi
  fi

  if [ "$action" = "start" ]; then
    if [ "$DEMO_PORT" != "$wanted" ]; then
      echo "Port $wanted is held by another program; serving the demo site on $DEMO_PORT instead."
    fi
    echo "Starting demo site on http://127.0.0.1:$DEMO_PORT ..."
    "$PYTHON_BIN" -m http.server "$DEMO_PORT" --directory "$DEMO_ROOT" &
    DEMO_PID=$!

    if ! wait_http "http://127.0.0.1:$DEMO_PORT/index.html" 20; then
      echo "WARNING: the demo site did not answer on port $DEMO_PORT (the service still works)." >&2
    fi
  fi
fi

note=""
if [ -z "$SERVICE_PID" ]; then
  note="Service on port $PORT was already running: reused, left untouched on exit."
fi
if [ "$NO_DEMO" != "1" ] && [ -z "$DEMO_PID" ]; then
  note="${note:+$note }Demo site on port $DEMO_PORT was already running: reused, left untouched on exit."
fi
if [ -z "$note" ]; then
  if [ "$NO_DEMO" = "1" ]; then
    note="Ctrl+C stops the service."
  else
    note="Ctrl+C stops the service and the demo site together."
  fi
fi

echo
echo "  Detection service : http://127.0.0.1:$PORT/admin    (API docs: /docs)"
if [ "$NO_DEMO" != "1" ]; then
  echo "  Demo site         : http://127.0.0.1:$DEMO_PORT/index.html"
  echo "  Attack catalog    : http://127.0.0.1:$DEMO_PORT/spoofed.html"
fi
echo "  Extension         : chrome://extensions -> Developer mode -> Load unpacked -> extension/"
echo
echo "  $note"
echo

if [ -n "$SERVICE_PID$DEMO_PID" ]; then
  wait
else
  # Nothing of ours to wait for (both ports were reused): block until Ctrl+C.
  while :; do sleep 1; done
fi
