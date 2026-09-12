"""Thread-safe vision engine wrapper for the web dashboard."""

from __future__ import annotations

import base64
import time
import threading
from typing import Optional, Dict, Any
from collections import deque

import cv2
import numpy as np

from config import Config, save_config
from tracker import VisionTracker
from controller import InputController, Mode
from gestures import GestureRecognizer, GestureType
from overlay import (
    draw_hud, draw_gesture_feedback, draw_debug_dot,
    draw_debug_trail, draw_gesture_state_label,
)


def _to_serializable(obj):
    """Recursively convert numpy types to native Python types for JSON."""
    if isinstance(obj, dict):
        return {k: _to_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [_to_serializable(v) for v in obj]
    elif isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return float(obj)
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


class GestureEngine:
    """Thread-safe wrapper around the vision pipeline.

    The main loop runs in a dedicated daemon thread. The web server
    reads the latest state via public properties (all guarded by a lock).
    """

    def __init__(self, config: Config) -> None:
        self._cfg = config
        self._lock = threading.Lock()
        self._running = False

        # Pipeline components (created in run())
        self._tracker: Optional[VisionTracker] = None
        self._controller: Optional[InputController] = None

        # Shared state (read by web, written by engine thread)
        self._latest_frame_jpeg: Optional[str] = None
        self._metrics: Dict[str, Any] = {}
        self._gesture_state: Dict[str, Any] = {}
        self._controller_status: Dict[str, Any] = {}
        self._show_hud = True
        self._show_debug = False
        self._show_landmarks = True
        self._fullscreen = False

    @property
    def latest_frame_jpeg(self) -> Optional[str]:
        with self._lock:
            return self._latest_frame_jpeg

    @property
    def metrics(self) -> Dict[str, Any]:
        with self._lock:
            return self._metrics.copy()

    @property
    def gesture_state(self) -> Dict[str, Any]:
        with self._lock:
            return self._gesture_state.copy()

    @property
    def controller_status(self) -> Dict[str, Any]:
        with self._lock:
            return self._controller_status.copy()

    def update_config_field(self, section: str, field: str, value: Any) -> bool:
        """Hot-reload a single config field. Returns True on success."""
        with self._lock:
            try:
                sub = getattr(self._cfg, section)
                setattr(sub, field, value)
                save_config(self._cfg)
                # Restart camera if device-related fields changed
                if section == "camera" and field in ("device", "auto_detect"):
                    self._restart_camera()
                return True
            except (AttributeError, TypeError):
                return False

    def _restart_camera(self) -> None:
        """Stop and restart the tracker with the new camera config."""
        try:
            if self._tracker:
                self._tracker.stop()
                self._tracker._cfg = self._cfg
                self._tracker.start()
                print("[Engine] Camera restarted with new device")
        except Exception as e:
            print(f"[Engine] Camera restart failed: {e}")

    def _safe_process(self, frame):
        """Process frame, returning None if tracker is mid-restart."""
        tracker = self._tracker
        if tracker is None or tracker._landmarker is None or tracker._cap is None:
            return None
        try:
            return tracker.process(frame)
        except Exception:
            return None

    def apply_full_config(self, data: dict) -> bool:
        """Replace the entire config from a dict (from UI)."""
        from config import _dict_to_config
        with self._lock:
            try:
                self._cfg = _dict_to_config(data)
                save_config(self._cfg)
                return True
            except Exception:
                return False

    def toggle_hud(self) -> bool:
        with self._lock:
            self._show_hud = not self._show_hud
            return self._show_hud

    def toggle_debug(self) -> bool:
        with self._lock:
            self._show_debug = not self._show_debug
            return self._show_debug

    def toggle_landmarks(self) -> bool:
        with self._lock:
            self._show_landmarks = not self._show_landmarks
            return self._show_landmarks

    def toggle_fullscreen(self) -> bool:
        with self._lock:
            self._fullscreen = not self._fullscreen
            return self._fullscreen

    def reset_filter(self) -> None:
        if self._tracker:
            self._tracker.reset_filter()

    def get_full_state(self) -> Dict[str, Any]:
        """Snapshot of all state for initial page load."""
        from dataclasses import asdict
        with self._lock:
            raw = {
                "metrics": self._metrics.copy(),
                "gesture_state": self._gesture_state.copy(),
                "controller_status": self._controller_status.copy(),
                "config": asdict(self._cfg),
                "show_hud": self._show_hud,
                "show_debug": self._show_debug,
                "show_landmarks": self._show_landmarks,
                "fullscreen": self._fullscreen,
            }
        return _to_serializable(raw)

    def run(self) -> None:
        """Main vision loop -- runs in a dedicated daemon thread."""
        self._tracker = VisionTracker()
        self._controller = InputController()

        try:
            self._tracker.start()
        except RuntimeError as e:
            print(f"[Engine] Failed to start tracker: {e}")
            return

        self._running = True
        fps_history: deque = deque(maxlen=60)
        latency_history: deque = deque(maxlen=60)
        quality_history: deque = deque(maxlen=60)
        hand_rate_history: deque = deque(maxlen=60)

        try:
            while self._running:
                loop_start = time.perf_counter()

                try:
                    ret, frame = self._tracker.read_frame()
                except Exception:
                    time.sleep(0.01)
                    continue
                if not ret or frame is None:
                    time.sleep(0.01)
                    continue

                data = self._safe_process(frame)
                if data is None:
                    time.sleep(0.01)
                    continue

                index_tip_smoothed = None
                if data["index_tip_roi"] is not None:
                    t = time.perf_counter()
                    ix, iy = data["index_tip_roi"]
                    index_tip_smoothed = self._tracker.filter(ix, iy, t)

                with self._lock:
                    show_hud = self._show_hud
                    show_debug = self._show_debug
                    show_landmarks = self._show_landmarks

                if show_landmarks:
                    frame = draw_debug_dot(frame, data, (0, 255, 0))
                    frame = draw_debug_trail(frame, data, max_points=5, alpha=0.3)

                screen_pos = self._controller.update(
                    index_tip_roi=index_tip_smoothed,
                    pinch_distances=data["pinch_distances"],
                    landmarks=data["landmarks"],
                    hand_detected=data["hand_detected"],
                    timestamp=time.perf_counter(),
                )

                if show_debug:
                    frame = self._tracker.draw_debug(frame, data)

                gesture_state = self._controller.recognizer.current
                if (gesture_state.type != GestureType.NONE
                        and gesture_state.type != GestureType.POINT):
                    frame = draw_gesture_feedback(
                        frame, gesture_state.type, screen_pos,
                        gesture_state.metadata,
                    )

                if show_hud:
                    draw_hud(
                        frame, data, self._controller.get_status(),
                        gesture_state, None, None,
                    )
                    frame = draw_gesture_state_label(
                        frame, self._controller, gesture_state, (255, 255, 255),
                    )

                encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 70]
                _, jpeg_buf = cv2.imencode(".jpg", frame, encode_param)
                jpeg_b64 = base64.b64encode(jpeg_buf).decode("utf-8")

                latency_ms = (time.perf_counter() - loop_start) * 1000

                fps_history.append(data["fps"])
                latency_history.append(latency_ms)
                quality_history.append(data["detection_quality"])
                hand_rate_history.append(1.0 if data["hand_detected"] else 0.0)

                def _mean(dq):
                    return float(np.mean(dq)) if dq else 0.0

                metrics = {
                    "fps": data["fps"],
                    "fps_avg": _mean(fps_history),
                    "latency_ms": latency_ms,
                    "latency_avg": _mean(latency_history),
                    "detection_quality": data["detection_quality"],
                    "quality_avg": _mean(quality_history),
                    "hand_detected": data["hand_detected"],
                    "hand_detection_rate": _mean(hand_rate_history),
                    "hand_scale": data.get("hand_scale", 0),
                    "pinch_distances": data.get("pinch_distances", {}),
                    "mode": self._controller.mode.value,
                    "gesture": gesture_state.type.value,
                    "timestamp": time.time(),
                }

                ctrl_status = _to_serializable(self._controller.get_status())

                gesture_dict = _to_serializable({
                    "type": gesture_state.type.value,
                    "is_active": gesture_state.is_active,
                    "metadata": {
                        k: (v.tolist() if isinstance(v, np.ndarray) else v)
                        for k, v in gesture_state.metadata.items()
                    },
                })

                with self._lock:
                    self._latest_frame_jpeg = jpeg_b64
                    self._metrics = metrics
                    self._gesture_state = gesture_dict
                    self._controller_status = ctrl_status

        except KeyboardInterrupt:
            pass
        finally:
            if self._tracker:
                self._tracker.stop()
            self._running = False

    def stop(self) -> None:
        self._running = False
