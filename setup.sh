#!/usr/bin/env bash
set -euo pipefail

# Gesture Control — one-shot setup script
# Downloads: MediaPipe hand_landmarker.task model + web dashboard CDN libraries

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

MODEL_URL_PRIMARY="https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
MODEL_URL_MIRROR="https://github.com/sanderdesnaijer/mediapipe-model-mirrors/releases/download/v1/hand_landmarker.task"
MODEL_PATH="$SCRIPT_DIR/hand_landmarker.task"

LIB_DIR="$SCRIPT_DIR/web/static/lib"
PICO_URL="https://cdn.jsdelivr.net/npm/@picocss/pico@2/css/pico.min.css"
SOCKETIO_URL="https://cdn.jsdelivr.net/npm/socket.io-client@4/dist/socket.io.min.js"
CHART_URL="https://cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.min.js"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

info()  { echo -e "${GREEN}[+]${NC} $*"; }
warn()  { echo -e "${YELLOW}[!]${NC} $*"; }
error() { echo -e "${RED}[-]${NC} $*"; }

download() {
    local url="$1" dest="$2" label="$3"
    if [ -f "$dest" ]; then
        info "$label already exists, skipping"
        return 0
    fi
    info "Downloading $label ..."
    if curl -fsSL --retry 3 --retry-delay 2 -o "$dest" "$url"; then
        info "$label downloaded ($(du -h "$dest" | cut -f1))"
    else
        error "Failed to download $label from $url"
        return 1
    fi
}

# ── 1. MediaPipe hand_landmarker.task ───────────────────────────────────────
echo ""
info "=== MediaPipe Model ==="
if [ -f "$MODEL_PATH" ]; then
    info "hand_landmarker.task already exists ($(du -h "$MODEL_PATH" | cut -f1)), skipping"
else
    download "$MODEL_URL_PRIMARY" "$MODEL_PATH" "hand_landmarker.task (primary)" \
        || download "$MODEL_URL_MIRROR" "$MODEL_PATH" "hand_landmarker.task (mirror)" \
        || { error "Could not download hand_landmarker.task. See README for manual download."; exit 1; }
fi

# ── 2. Web dashboard CDN libraries ─────────────────────────────────────────
echo ""
info "=== Web Dashboard Libraries ==="
mkdir -p "$LIB_DIR"

download "$PICO_URL"      "$LIB_DIR/pico.min.css"      "pico.min.css (Pico CSS)"
download "$SOCKETIO_URL"  "$LIB_DIR/socket.io.min.js"  "socket.io.min.js"
download "$CHART_URL"     "$LIB_DIR/chart.min.js"       "chart.min.js"

# ── 3. Python dependencies ─────────────────────────────────────────────────
echo ""
info "=== Python Dependencies ==="
if [ -d "$SCRIPT_DIR/.venv" ]; then
    info "Virtual environment found"
else
    warn "No .venv found — run: python -m venv .venv && source .venv/bin/activate"
fi

if [ -f "$SCRIPT_DIR/.venv/bin/pip" ]; then
    info "Installing Python packages..."
    "$SCRIPT_DIR/.venv/bin/pip" install -q -r "$SCRIPT_DIR/requirements.txt"
    "$SCRIPT_DIR/.venv/bin/pip" install -q -r "$SCRIPT_DIR/requirements_web.txt"
    info "Python packages installed"
else
    warn "pip not found in .venv — install manually with:"
    warn "  pip install -r requirements.txt && pip install -r requirements_web.txt"
fi

# ── Done ────────────────────────────────────────────────────────────────────
echo ""
info "Setup complete!"
echo ""
echo "  Run CLI mode:       .venv/bin/python main.py"
echo "  Run web dashboard:  .venv/bin/python run_dashboard.py"
echo "  Open dashboard:     http://localhost:5000"
echo ""
