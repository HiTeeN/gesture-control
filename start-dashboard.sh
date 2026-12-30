#!/usr/bin/env bash
# Gesture Control — web dashboard (http://127.0.0.1:5000)
set -e
cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
VENV="${GESTURE_VENV:-/home/hiteen/Projects/gesture-control-venv}"
exec "$VENV/bin/python" run_dashboard.py --host 127.0.0.1 --port "${PORT:-5000}" "$@"
