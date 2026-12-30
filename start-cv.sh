#!/usr/bin/env bash
# Gesture Control — OpenCV window mode (no web dashboard)
set -e
cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
VENV="${GESTURE_VENV:-/home/hiteen/Projects/gesture-control-venv}"
exec "$VENV/bin/python" main.py "$@"
