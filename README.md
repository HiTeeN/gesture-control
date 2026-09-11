# Gesture Control

A hand gesture controller for Linux desktops using MediaPipe hand tracking, OpenCV, and pynput. Control your mouse, keyboard, and windows with hand gestures captured from a webcam or DroidCam video feed. Includes a real-time web dashboard for monitoring and configuration.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Status](https://img.shields.io/badge/Status-Active-brightgreen)

## Features

- **15+ gestures** — Left/Right/Middle click, drag, double-click, scroll, swipe, mode switch, peace sign, fist, escape
- **Per-finger thresholds** — Independent click thresholds for left, right, and middle finger pinches
- **Smoothed tracking** — EMA filtering + OneEuro filter for jitter-free movement
- **Web dashboard** — Real-time video feed, FPS/latency charts, gesture log, and full settings panel
- **Fullscreen mode** — Expand camera feed to full screen
- **DroidCam support** — Use your phone as a webcam via WiFi or USB
- **Live camera switching** — Switch between cameras without restarting
- **X11 window dragging** — Swipe up/down to drag windows via Alt+click
- **Configurable** — YAML config file with live-reload support

## Demo

The web dashboard provides a real-time view of:
- Camera feed with gesture overlay
- FPS, latency, detection quality metrics
- Real-time charts (FPS, latency, quality, hand rate)
- Gesture log with timestamps
- 6-tab settings panel with 30+ configurable parameters

## Installation

### Prerequisites

- Python 3.10+
- Linux (X11 display server)
- Webcam or DroidCam
- `curl` (for downloading model/lib files)

### Quick Start

```bash
# Clone the repository
git clone https://github.com/PioBisleri/gesture-control.git
cd gesture-control

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Run setup (downloads model + web libs + installs packages)
bash setup.sh

# Run OpenCV-only mode
python main.py

# Or run web dashboard mode
python run_dashboard.py
# Then open http://localhost:5000 in your browser
```

### What `setup.sh` downloads

The setup script fetches these files (not committed to git):

| File | Purpose | Size |
|------|---------|------|
| `hand_landmarker.task` | MediaPipe hand tracking model | ~7.5 MB |
| `web/static/lib/pico.min.css` | CSS framework for dashboard | ~82 KB |
| `web/static/lib/socket.io.min.js` | WebSocket client for live updates | ~46 KB |
| `web/static/lib/chart.min.js` | Real-time performance charts | ~204 KB |

### Manual download (if setup.sh fails)

If the automatic download doesn't work in your region:

```bash
# Hand landmarker model — place in project root
curl -L -o hand_landmarker.task \
  "https://github.com/sanderdesnaijer/mediapipe-model-mirrors/releases/download/v1/hand_landmarker.task"

# Web dashboard libs — place in web/static/lib/
mkdir -p web/static/lib
curl -L -o web/static/lib/pico.min.css "https://cdn.jsdelivr.net/npm/@picocss/pico@2/css/pico.min.css"
curl -L -o web/static/lib/socket.io.min.js "https://cdn.jsdelivr.net/npm/socket.io-client@4/dist/socket.io.min.js"
curl -L -o web/static/lib/chart.min.js "https://cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.min.js"
```

### DroidCam Setup (If Your PC camera isn't good enough)

1. Install [DroidCam](https://www.dev47apps.com/) on your phone and PC
2. Connect via WiFi or USB
3. DroidCam appears as a V4L2 device (`/dev/video1` or similar)
4. Select it in the Camera tab of the dashboard
5. The app auto-detects all available video devices

## Configuration

All settings are stored in `~/.gesture_control/config.yaml`. Key options:

```yaml
gestures:
  left_click_threshold: 0.06    # Left click pinch threshold
  left_click_release: 0.09      # Left click release threshold
  right_click_threshold: 0.07   # Right click pinch threshold
  right_click_release: 0.10     # Right click release threshold
  middle_click_threshold: 0.06  # Middle click pinch threshold
  middle_click_release: 0.09    # Middle click release threshold
  pinch_hold_time: 0.08         # Minimum contact time (seconds)
  pinch_ema_alpha: 0.35         # EMA smoothing factor
  swipe_drag_enabled: true      # Swipe as window drag
  double_click_cooldown_sec: 0.35

camera:
  device: 0                     # Can be int index or "/dev/video1"
  width: 640
  height: 480
  target_fps: 30
```

## Gesture Reference

| Gesture | How To | Action |
|---------|--------|--------|
| Left Click | Thumb-index pinch | Left click |
| Right Click | Thumb-middle pinch | Right click |
| Middle Click | Thumb-ring pinch | Middle click |
| Drag | Left click + movement | Mouse drag |
| Double Click | Rapid two pinches | Two left clicks |
| Scroll | Three-finger pinch + vertical move | Scroll up/down |
| Swipe Left | Open hand, move left | Alt+Tab (next window) |
| Swipe Right | Open hand, move right | Alt+Shift+Tab (prev window) |
| Swipe Up | Open hand, move up | Alt+drag window up |
| Swipe Down | Open hand, move down | Alt+drag window down |
| Mode Switch | Thumb-pinky pinch | Toggle mouse/keyboard mode |
| Peace Sign | Index+middle extended | Take screenshot |
| Fist | All fingers curled | Escape + release all buttons |

## Keyboard Mode

When in keyboard mode (triggered by mode switch gesture), the app types characters. Use the keyboard overlay on screen to type.

## Project Structure

```
gesture-control/
├── main.py              # OpenCV-only entry point
├── run_dashboard.py     # Web dashboard entry point
├── setup.sh             # One-shot setup script (downloads model + libs)
├── config.py            # Configuration dataclasses and loader
├── gestures.py          # Gesture state machine
├── controller.py        # Input controller (pynput mouse/keyboard)
├── tracker.py           # Vision tracker (MediaPipe + OpenCV)
├── overlay.py           # Drawing functions for HUD overlay
├── filter.py            # OneEuro filter implementation
├── calibration.py       # Screen calibration utilities
├── keyboard.py          # Virtual keyboard overlay
├── requirements.txt     # Python dependencies
├── requirements_web.txt # Web dashboard dependencies
├── hand_landmarker.task # MediaPipe model (downloaded by setup.sh)
├── web/                 # Flask web dashboard
│   ├── engine.py        # Thread-safe vision engine
│   ├── server.py        # Flask + SocketIO app factory
│   ├── metrics.py       # Metrics collector
│   ├── templates/
│   │   └── dashboard.html
│   └── static/
│       ├── css/dashboard.css
│       ├── js/app.js
│       ├── js/charts.js
│       ├── js/settings.js
│       ├── js/video.js
│       └── lib/          # CDN libraries (downloaded by setup.sh)
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .gitignore
├── LICENSE
├── README.md
└── CONTRIBUTING.md
```

## Running with Docker

```bash
# Build and run
docker-compose up --build

# Access dashboard at http://localhost:5000
```

## Development

```bash
# Lint
pip install ruff
ruff check --line-length 100 .
ruff format --check --line-length 100 .

# Type check
pip install mypy
mypy --ignore-missing-imports config.py gestures.py controller.py

# Run tests
pip install pytest
pytest tests/ -v
```

## Troubleshooting

### No hand detected
- Check camera connection and lighting
- Try adjusting `min_detection_confidence` in config
- The camera index may need to change

### Gestures not triggering
- Lower `pinch_click_threshold` if pinch is too hard to detect
- Reduce `pinch_hold_time` for snappier response
- Check `pinch_ema_alpha` — higher values = more responsive

### DroidCam not detected
- Ensure DroidCam is running and connected
- Check `/dev/video*` devices exist
- Verify user is in `video` group: `sudo usermod -aG video $USER`

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

MIT License — see [LICENSE](LICENSE) for details.
