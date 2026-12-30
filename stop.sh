#!/usr/bin/env bash
# Stop a running Gesture Control instance (dashboard or cv2 mode)
pkill -f "[r]un_dashboard.py" 2>/dev/null && echo "dashboard stopped"
pkill -f "[g]esture-control-venv/bin/python main.py" 2>/dev/null && echo "cv mode stopped"
exit 0
