#!/usr/bin/env bash
# Gesture Control — OpenCV window mode (no web dashboard)
set -e
cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
exec .venv/bin/python main.py "$@"
