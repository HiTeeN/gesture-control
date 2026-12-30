#!/usr/bin/env bash
# Record pinch distances from the webcam to tune gesture thresholds
set -e
cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
exec .venv/bin/python tools/pinch_recorder.py "$@"
