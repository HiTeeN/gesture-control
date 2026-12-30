#!/usr/bin/env bash
# Stop a running Gesture Control instance (dashboard or cv2 mode)
pkill -f "run_dashboard.py" 2>/dev/null && echo "dashboard stopped"
pkill -f "gesture-control/main.py" 2>/dev/null && echo "cv mode stopped"
pkill -f "gesture-control.*main\.py" 2>/dev/null
exit 0
