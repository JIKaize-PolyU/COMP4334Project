#!/usr/bin/env bash
# Launch the local detection service (127.0.0.1:8000).
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON_BIN="${PYTHON_BIN:-python}"
echo "Starting detection service on http://127.0.0.1:8000 (Ctrl+C to stop)"
echo "Admin page: http://127.0.0.1:8000/admin"
exec "$PYTHON_BIN" -m service.main
