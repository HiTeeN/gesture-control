"""Visual overlays: calibration guides, HUD, gesture state indicators."""

from __future__ import annotations

import cv2
import numpy as np
from typing import List, Optional, Tuple

from config import get_config
from calibration import CalibrationStage
from gestures import GestureType

# Module-level state for debug trail (avoids function-attribute anti-pattern)
_trail_points: list = []


GESTURE_ICONS = {
    GestureType.NONE: "",
    GestureType.POINT: "POINT",
    GestureType.LEFT_CLICK: "L-CLICK",
    GestureType.RIGHT_CLICK: "R-CLICK",
    GestureType.MIDDLE_CLICK: "M-CLICK",
    GestureType.DRAG: "DRAG",
    GestureType.DRAG_WINDOW: "WIN-DRAG",
    GestureType.DOUBLE_CLICK: "D-CLICK",
    GestureType.SCROLL: "SCROLL",
    GestureType.SWIPE_LEFT: "SWIPE-L",
    GestureType.SWIPE_RIGHT: "SWIPE-R",
    GestureType.SWIPE_UP: "SWIPE-U",
    GestureType.SWIPE_DOWN: "SWIPE-D",
    GestureType.MODE_SWITCH: "MODE",
    GestureType.PEACE: "PEACE",
    GestureType.FIST: "FIST",
    GestureType.ESCAPE: "ESC",
}

GESTURE_COLORS = {
    GestureType.NONE: (200, 200, 200),
    GestureType.POINT: (0, 255, 0),
    GestureType.LEFT_CLICK: (0, 255, 255),
    GestureType.RIGHT_CLICK: (0, 165, 255),
    GestureType.MIDDLE_CLICK: (0, 255, 128),
    GestureType.DRAG: (255, 0, 255),
    GestureType.DRAG_WINDOW: (255, 128, 0),
    GestureType.DOUBLE_CLICK: (128, 0, 255),
    GestureType.SCROLL: (255, 255, 0),
    GestureType.SWIPE_LEFT: (0, 255, 0),
    GestureType.SWIPE_RIGHT: (0, 255, 0),
    GestureType.SWIPE_UP: (0, 255, 0),
    GestureType.SWIPE_DOWN: (0, 255, 0),
    GestureType.MODE_SWITCH: (255, 0, 0),
    GestureType.PEACE: (255, 255, 255),
    GestureType.FIST: (128, 128, 128),
    GestureType.ESCAPE: (0, 0, 255),
}


def draw_calibration_overlay(
    frame: np.ndarray,
    stage: CalibrationStage,
    roi_corners: List[Tuple[int, int]],
    screen_corners: List[Tuple[int, int]],
    current_point: int,
) -> np.ndarray:
    """Draw calibration overlay with instructions and corner markers."""
    h, w = frame.shape[:2]
    cfg = get_config()

    # Semi-transparent dark overlay
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, h), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)

    # Instruction text
    instructions = {
        CalibrationStage.ROI_TL: "Click TOP-LEFT of interaction area",
        CalibrationStage.ROI_TR: "Click TOP-RIGHT of interaction area",
        CalibrationStage.ROI_BR: "Click BOTTOM-RIGHT of interaction area",
        CalibrationStage.ROI_BL: "Click BOTTOM-LEFT of interaction area",
        CalibrationStage.SCREEN_TL: "Tap TOP-LEFT corner of screen",
        CalibrationStage.SCREEN_TR: "Tap TOP-RIGHT corner of screen",
        CalibrationStage.SCREEN_BR: "Tap BOTTOM-RIGHT corner of screen",
        CalibrationStage.SCREEN_BL: "Tap BOTTOM-LEFT corner of screen",
    }

    if stage in instructions:
        text = instructions[stage]
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 1.0
        thickness = 2
        (tw, th), _ = cv2.getTextSize(text, font, font_scale, thickness)
        tx = (w - tw) // 2
        ty = 80
        # Background for text
        cv2.rectangle(frame, (tx - 10, ty - th - 10), (tx + tw + 10, ty + 10), (0, 0, 0), -1)
        cv2.putText(frame, text, (tx, ty), font, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)

    # Progress indicator
    roi_stage_map = {
        CalibrationStage.ROI_TL: 0,
        CalibrationStage.ROI_TR: 1,
        CalibrationStage.ROI_BR: 2,
        CalibrationStage.ROI_BL: 3,
    }
    screen_stage_map = {
        CalibrationStage.SCREEN_TL: 0,
        CalibrationStage.SCREEN_TR: 1,
        CalibrationStage.SCREEN_BR: 2,
        CalibrationStage.SCREEN_BL: 3,
    }

    if stage in roi_stage_map:
        phase = "ROI Calibration"
        total = 4
        done = roi_stage_map[stage]
    elif stage in screen_stage_map:
        phase = "Screen Calibration"
        total = 4
        done = screen_stage_map[stage]
    else:
        phase = ""
        total = 0
        done = 0

    if phase:
        progress_text = f"{phase}: {done}/{total}"
        cv2.putText(frame, progress_text, (w - 250, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1, cv2.LINE_AA)

    # Draw existing ROI corners
    is_roi_stage = stage in roi_stage_map
    corners = roi_corners if is_roi_stage else screen_corners
    for i, (x, y) in enumerate(corners):
        color = (0, 255, 0) if i < current_point else (0, 255, 255)
        cv2.circle(frame, (x, y), 12, color, -1)
        cv2.circle(frame, (x, y), 14, (255, 255, 255), 2)
        cv2.putText(frame, str(i + 1), (x - 5, y + 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2, cv2.LINE_AA)

    # Draw lines connecting ROI corners
    if len(roi_corners) >= 2:
        pts = np.array(roi_corners, dtype=np.int32)
        cv2.polylines(frame, [pts], True, (100, 149, 237), 2)

    return frame


def draw_hud(
    frame: np.ndarray,
    tracker_data: dict,
    controller_status: dict,
    gesture_state: Optional[object] = None,
    keyboard_hover: Optional[str] = None,
    calibrator_stage: Optional[CalibrationStage] = None,
) -> np.ndarray:
    """Draw the main HUD with performance and state info."""
    cfg = get_config()
    if not cfg.hud.enabled:
        return frame

    h, w = frame.shape[:2]
    x, y = 10, 25
    line_h = 22
    color = (0, 255, 0)
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = cfg.hud.font_scale
    thick = cfg.hud.font_thickness

    lines = []

    # FPS
    lines.append(f"FPS: {tracker_data.get('fps', 0):.1f}")

    # Hand detection
    hand = tracker_data.get('hand_detected', False)
    quality = tracker_data.get('detection_quality', 0)
    if cfg.hud.show_detection_quality:
        lines.append(f"Hand: {'YES' if hand else 'NO'} ({quality:.0%})")
    else:
        lines.append(f"Hand: {'YES' if hand else 'NO'}")

    # Mode
    lines.append(f"Mode: {controller_status.get('mode', 'mouse').upper()}")

    # Screen position
    pos = controller_status.get('screen_pos', (0, 0))
    lines.append(f"Cursor: ({pos[0]}, {pos[1]})")

    # Coordinate lock
    lock = controller_status.get('lock_active', False)
    lines.append(f"Lock: {'ON' if lock else 'OFF'}")

    # Click states
    left = controller_status.get('left_state', 'up')
    right = controller_status.get('right_state', 'up')
    lines.append(f"L:{left[0].upper()} R:{right[0].upper()}")
    
    # Click active indicators
    if left == 'down':
        lines.append("L-Click: ACTIVE")
    if right == 'down':
        lines.append("R-Click: ACTIVE")

    # Gesture state
    if cfg.hud.show_gesture_state and gesture_state:
        gtype = gesture_state.type if hasattr(gesture_state, 'type') else GestureType.NONE
        gname = GESTURE_ICONS.get(gtype, gtype.value if isinstance(gtype, GestureType) else str(gtype))
        lines.append(f"Gesture: {gname}")

    # Keyboard hover
    if keyboard_hover:
        lines.append(f"Key: {keyboard_hover}")

    # Calibration status
    if calibrator_stage and calibrator_stage != CalibrationStage.IDLE:
        lines.append(f"Calibrating: {calibrator_stage.value}")

    # Pinch distances (debug)
    if tracker_data.get('pinch_distances'):
        for name, dist in tracker_data['pinch_distances'].items():
            lines.append(f"{name}: {dist:.3f}")

    # Draw lines with overflow protection
    max_lines = min(len(lines), (h - 60) // line_h)
    for i, line in enumerate(lines[:max_lines]):
        cv2.putText(frame, line, (x, y + i * line_h), font, scale, color, thick, cv2.LINE_AA)

    # Detection quality bar
    if cfg.hud.show_detection_quality:
        bar_x, bar_y = 10, h - 40
        bar_w, bar_h = 200, 12
        q = quality
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (50, 50, 50), -1)
        fill_color = (0, 200, 255) if q > 0.6 else (80, 140, 230) if q > 0.3 else (100, 149, 237)
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x + int(bar_w * q), bar_y + bar_h), fill_color, -1)
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (100, 100, 100), 1)
        cv2.putText(frame, "Detection Quality", (bar_x, bar_y - 5),
                    font, 0.4, (200, 200, 200), 1, cv2.LINE_AA)

    return frame


def draw_gesture_feedback(
    frame: np.ndarray,
    gesture_type: GestureType,
    position: Tuple[int, int],
    metadata: dict,
) -> np.ndarray:
    """Draw visual feedback for active gestures at cursor position."""
    x, y = position
    color = GESTURE_COLORS.get(gesture_type, (255, 255, 255))

    if gesture_type == GestureType.DRAG:
        # Drag line from start to current
        start = metadata.get("drag_start")
        if start is not None and len(start) >= 2:
            sx, sy = int(start[0]), int(start[1])
            cv2.line(frame, (sx, sy), (x, y), color, 3)
            cv2.circle(frame, (sx, sy), 8, color, 2)

    elif gesture_type == GestureType.SCROLL:
        # Scroll indicator
        dy = metadata.get("scroll_dy", 0)
        cv2.putText(frame, f"Scroll: {dy:+.1f}", (x + 20, y - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA)
        # Up/down arrow
        if dy > 0:
            cv2.arrowedLine(frame, (x, y + 15), (x, y - 15), color, 3, tipLength=0.3)
        else:
            cv2.arrowedLine(frame, (x, y - 15), (x, y + 15), color, 3, tipLength=0.3)

    elif gesture_type in (GestureType.SWIPE_LEFT, GestureType.SWIPE_RIGHT,
                          GestureType.SWIPE_UP, GestureType.SWIPE_DOWN):
        # Swipe arrow
        vel = metadata.get("velocity", [0, 0])
        vx, vy = vel[0] * 50, vel[1] * 50
        cv2.arrowedLine(frame, (x, y), (int(x + vx), int(y + vy)), color, 4, tipLength=0.3)
        cv2.putText(frame, gesture_type.value.upper(), (x + 30, y - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)

    elif gesture_type == GestureType.LEFT_CLICK:
        # Click animation
        cv2.circle(frame, (x, y), 15, color, 2)
        cv2.circle(frame, (x, y), 8, color, -1)

    elif gesture_type == GestureType.RIGHT_CLICK:
        cv2.circle(frame, (x, y), 15, color, 2)
        cv2.line(frame, (x - 8, y - 8), (x + 8, y + 8), color, 3)
        cv2.line(frame, (x + 8, y - 8), (x - 8, y + 8), color, 3)

    elif gesture_type == GestureType.MODE_SWITCH:
        cv2.putText(frame, "MODE SWITCH", (x - 60, y - 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)

    return frame


def draw_debug_dot(
    frame: np.ndarray,
    tracker_data: dict,
    color: Tuple[int, int, int] = (100, 149, 237),
) -> np.ndarray:
    """Draw deep blue dot at index fingertip if hand detected."""
    if not get_config().hud.show_dot:
        return frame

    if tracker_data.get('landmarks') is not None and tracker_data.get('hand_detected', False):
        lms = tracker_data['landmarks']
        h, w = frame.shape[:2]
        idx_tip = lms[8]  # Index fingertip
        px, py = int(idx_tip[0] * w), int(idx_tip[1] * h)
        cv2.circle(frame, (px, py), 8, color, -1)
        cv2.circle(frame, (px, py), 10, (60, 90, 180), 2)

    return frame


def draw_debug_trail(
    frame: np.ndarray,
    tracker_data: dict,
    max_points: int = 5,
    alpha: float = 0.3,
) -> np.ndarray:
    """Draw fading trail of index fingertip positions."""
    global _trail_points
    if not get_config().hud.show_trail:
        return frame

    if tracker_data.get('landmarks') is not None and tracker_data.get('hand_detected', False):
        lms = tracker_data['landmarks']
        h, w = frame.shape[:2]
        idx_tip = lms[8]  # Index fingertip
        px, py = int(idx_tip[0] * w), int(idx_tip[1] * h)

        # Add current position
        _trail_points.append((px, py))
        if len(_trail_points) > max_points:
            _trail_points.pop(0)

        # Draw fading trail
        for i, (x, y) in enumerate(_trail_points):
            thickness = int(4 * (1 - i / max_points))
            size = int(6 * (1 - i / max_points))
            if size > 1:
                c_alpha = int(255 * (1 - i / max_points))
                color = (80, 120, 200)
                cv2.circle(frame, (x, y), size, color, thickness)
    else:
        # Reset trail if hand not detected
        _trail_points = []

    return frame


def draw_gesture_state_label(
    frame: np.ndarray,
    controller,
    gesture_state,
    color: Tuple[int, int, int] = (255, 255, 255),
) -> np.ndarray:
    """Draw current gesture state label on frame."""
    if not get_config().hud.show_gesture_state:
        return frame

    gtype = gesture_state.type if hasattr(gesture_state, 'type') else GestureType.NONE
    if gtype == GestureType.NONE:
        return frame

    gname = GESTURE_ICONS.get(gtype, gtype.value if isinstance(gtype, GestureType) else str(gtype))
    # Position at top-right of ROI or screen info
    cfg = get_config()
    h, w = frame.shape[:2]
    # Place near top-left of screen info area
    cx, cy = 10, h - 80

    cv2.putText(frame, f"Gesture: {gname}", (cx, cy),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA)

    # Show secondary info if active
    if gesture_state.is_active:
        mt = gesture_state.metadata
        if gtype == GestureType.DRAG and 'drag_start' in mt:
            cv2.putText(frame, f"Drag active", (cx, cy + 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)
        elif gtype == GestureType.SCROLL and 'scroll_dy' in mt:
            cv2.putText(frame, f"Scroll: {mt['scroll_dy']:+.1f}", (cx, cy + 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)
        elif gtype in (GestureType.SWIPE_LEFT, GestureType.SWIPE_RIGHT,
                       GestureType.SWIPE_UP, GestureType.SWIPE_DOWN) and 'velocity' in mt:
            cv2.putText(frame, f"Swipe: {gtype.value.upper()}", (cx, cy + 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)

    return frame


def draw_keyboard_overlay(
    frame: np.ndarray,
    keys: List[object],  # List of Key objects from keyboard.py
    hovered_key: Optional[object],
    pressed_key: Optional[object],
    shift_active: bool,
    caps_lock: bool,
) -> np.ndarray:
    """Draw virtual keyboard with enhanced visuals."""
    if not keys:
        return frame

    cfg = get_config()

    # Keyboard background panel
    overlay = frame.copy()
    min_x = min(k.x for k in keys) - cfg.keyboard.margin_x
    max_x = max(k.x + k.w for k in keys) + cfg.keyboard.margin_x
    min_y = min(k.y for k in keys) - cfg.keyboard.margin_y
    max_y = max(k.y + k.h for k in keys) + cfg.keyboard.margin_y

    cv2.rectangle(overlay, (min_x, min_y), (max_x, max_y), (25, 25, 35), -1)
    cv2.addWeighted(overlay, cfg.keyboard.bg_alpha, frame, 1 - cfg.keyboard.bg_alpha, 0, frame)

    # Draw all key backgrounds in a single overlay pass (not per-key)
    key_overlay = frame.copy()
    for key in keys:
        is_hovered = (key == hovered_key)
        is_pressed = (key == pressed_key)

        if is_pressed:
            bg_color = (0, 180, 255)
            alpha = cfg.keyboard.hover_alpha
        elif is_hovered:
            bg_color = (80, 200, 100)
            alpha = cfg.keyboard.hover_alpha
        else:
            bg_color = (55, 55, 65)
            alpha = cfg.keyboard.bg_alpha

        # Draw key background onto the single overlay
        cv2.rectangle(key_overlay, (key.x, key.y), (key.x + key.w, key.y + key.h), bg_color, -1, cv2.LINE_AA)

        # Handle SHIFT/CAPS active state
        if key.label in ("SHIFT", "CAPS"):
            is_active = (key.label == "SHIFT" and shift_active) or (key.label == "CAPS" and caps_lock)
            if is_active:
                cv2.rectangle(key_overlay, (key.x, key.y), (key.x + key.w, key.y + key.h), (0, 180, 100), -1, cv2.LINE_AA)

    # Blend once for all keys
    cv2.addWeighted(key_overlay, 0.5, frame, 0.5, 0, frame)

    # Draw borders and labels (no blending needed)
    for key in keys:
        is_hovered = (key == hovered_key)

        border_color = (150, 150, 160) if not is_hovered else (200, 255, 200)
        cv2.rectangle(frame, (key.x, key.y), (key.x + key.w, key.y + key.h), border_color, 1, cv2.LINE_AA)

        label = key.label
        font = cv2.FONT_HERSHEY_SIMPLEX
        (tw, th), _ = cv2.getTextSize(label, font, cfg.keyboard.text_scale, cfg.keyboard.text_thickness)
        tx = key.x + (key.w - tw) // 2
        ty = key.y + (key.h + th) // 2
        cv2.putText(frame, label, (tx, ty), font, cfg.keyboard.text_scale,
                    (240, 240, 240), cfg.keyboard.text_thickness, cv2.LINE_AA)

    # Mode indicator
    cv2.putText(frame, "KEYBOARD MODE - Pinch to type  |  SHIFT/CAPS for caps",
                (min_x, min_y - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 220, 255), 1, cv2.LINE_AA)

    return frame