"""Gesture recognition: pose classification, state machines, temporal smoothing."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

import numpy as np

from config import get_config


class GestureType(Enum):
    NONE = "none"
    POINT = "point"
    LEFT_CLICK = "left_click"
    RIGHT_CLICK = "right_click"
    MIDDLE_CLICK = "middle_click"
    DRAG = "drag"
    DRAG_WINDOW = "drag_window"
    DOUBLE_CLICK = "double_click"
    SCROLL = "scroll"
    SWIPE_LEFT = "swipe_left"
    SWIPE_RIGHT = "swipe_right"
    SWIPE_UP = "swipe_up"
    SWIPE_DOWN = "swipe_down"
    MODE_SWITCH = "mode_switch"
    PEACE = "peace"
    FIST = "fist"
    ESCAPE = "escape"


class HandPose(Enum):
    OPEN = "open"
    FIST = "fist"
    PEACE = "peace"
    POINTING = "pointing"
    PARTIAL = "partial"


@dataclass
class GestureState:
    type: GestureType = GestureType.NONE
    start_pos: Optional[np.ndarray] = None
    start_time: float = 0.0
    is_active: bool = False
    metadata: dict = field(default_factory=dict)

    def reset(self) -> None:
        self.type = GestureType.NONE
        self.start_pos = None
        self.start_time = 0.0
        self.is_active = False
        self.metadata.clear()


class GestureRecognizer:
    """Recognizes gestures from hand landmarks and pinch distances."""

    def __init__(self) -> None:
        self._cfg = get_config()
        self.current = GestureState()
        self._prev_landmarks: Optional[np.ndarray] = None
        self._prev_time: float = time.perf_counter()

        # EMA-smoothed pinch distances (already smoothed by tracker)
        self._pinch_ema: dict[str, float] = {}

        # Swipe detection
        self._swipe_cooldown_until: float = 0.0
        self._mode_cooldown_until: float = 0.0
        self._velocity_buffer: list[np.ndarray] = []
        self._velocity_buffer_len = 5

        # Double click tracking
        self._last_left_click_time: float = 0.0
        self._click_count: int = 0

        # Swipe drag state
        self._swipe_drag_active: bool = False
        self._swipe_drag_start: Optional[np.ndarray] = None

        # Escape state
        self._escape_triggered: bool = False

        # Drag state
        self._drag_started: bool = False

        # Pinch hold-time tracking (prevent accidental triggers)
        self._pinch_hold_times: dict[str, float] = {
            "left_click": 0.0,
            "right_click": 0.0,
            "middle_click": 0.0,
            "mode_switch": 0.0,
        }
        self._fist_start_time: float = 0.0
        self._pinch_hold_required = 0.08  # 80ms minimum contact before registering
        self._pinch_pressed: dict[str, bool] = {
            "left_click": False,
            "right_click": False,
            "middle_click": False,
            "mode_switch": False,
        }

    def update(
        self,
        landmarks: Optional[np.ndarray],
        pinch_distances: dict,
        hand_detected: bool,
    ) -> GestureState:
        """Update gesture state machine. Returns current gesture state."""
        now = time.perf_counter()
        dt = now - self._prev_time
        self._prev_time = now

        if not hand_detected or landmarks is None:
            self._reset_all()
            return self.current

        # 1. Classify hand pose
        pose = self._classify_pose(landmarks)

        # 2. Update EMA pinch distances (already smoothed by tracker)
        for key, value in pinch_distances.items():
            self._pinch_ema[key] = value

        # 3. Get EMA distances
        avg_pinch = self._pinch_ema.copy()

        # 4. State machine transitions
        self._update_state_machine(pose, landmarks, avg_pinch, dt)

        # 5. Update velocity buffer for swipe detection
        if self._prev_landmarks is not None:
            # Use index fingertip (landmark 8) for velocity
            velocity = landmarks[8][:2] - self._prev_landmarks[8][:2]
            speed = np.linalg.norm(velocity) / dt if dt > 0 else 0
            self._velocity_buffer.append(velocity)
            if len(self._velocity_buffer) > self._velocity_buffer_len:
                self._velocity_buffer.pop(0)

        self._prev_landmarks = landmarks.copy()

        return self.current

    def _classify_pose(self, lms: np.ndarray) -> HandPose:
        """Classify hand pose based on fingertip positions relative to MCPs."""
        # Finger tips and their corresponding MCPs
        # Thumb: tip=4, MCP=2 (using IP joint as reference)
        # Index: tip=8, MCP=5
        # Middle: tip=12, MCP=9
        # Ring: tip=16, MCP=13
        # Pinky: tip=20, MCP=17

        tips = [4, 8, 12, 16, 20]
        mcps = [2, 5, 9, 13, 17]

        # Check if each finger is extended (tip above MCP in image coordinates = lower y)
        extended = []
        for tip, mcp in zip(tips, mcps):
            # In normalized coords, y increases downward
            is_extended = lms[tip][1] < lms[mcp][1]
            extended.append(is_extended)

        num_extended = sum(extended)

        # Peace sign: index and middle extended, others curled
        if extended[1] and extended[2] and not extended[0] and not extended[3] and not extended[4]:
            return HandPose.PEACE

        # Pointing: only index extended. Must be checked BEFORE the fist branch:
        # "only index extended" also has num_extended == 1 and was swallowed by FIST,
        # so pointing the finger (cursor control) produced ESCAPE on every frame.
        if extended[1] and not extended[0] and not extended[2] and not extended[3] and not extended[4]:
            return HandPose.POINTING

        # Fist: no fingers extended (or only thumb)
        if num_extended <= 1:
            return HandPose.FIST

        # Open hand: all fingers extended
        if num_extended >= 4:
            return HandPose.OPEN

        return HandPose.PARTIAL

    def _update_state_machine(
        self,
        pose: HandPose,
        landmarks: np.ndarray,
        avg_pinch: dict,
        dt: float,
    ) -> None:
        """Main gesture state machine with hold-time confirmation."""
        now = time.perf_counter()

        left_pinch = avg_pinch.get("left_click", 1.0)
        right_pinch = avg_pinch.get("right_click", 1.0)
        middle_pinch = avg_pinch.get("middle_click", 1.0)
        mode_pinch = avg_pinch.get("mode_switch", 1.0)

        click_thresh = self._cfg.gestures.left_click_threshold
        release_thresh = self._cfg.gestures.left_click_release
        right_click_thresh = self._cfg.gestures.right_click_threshold
        right_click_release = self._cfg.gestures.right_click_release
        middle_click_thresh = self._cfg.gestures.middle_click_threshold
        middle_click_release = self._cfg.gestures.middle_click_release
        mode_thresh = self._cfg.gestures.pinch_mode_switch_threshold
        mode_release = self._cfg.gestures.pinch_mode_switch_release
        hold_time = self._cfg.gestures.pinch_hold_time

        # --- Mode Switch (thumb-pinky) ---
        if self.current.type == GestureType.MODE_SWITCH:
            if mode_pinch >= mode_release:
                self._pinch_hold_times["mode_switch"] = 0.0
                self.current.reset()
        elif mode_pinch <= mode_thresh:
            self._pinch_hold_times["mode_switch"] += dt
            if self._pinch_hold_times["mode_switch"] >= hold_time and now > self._mode_cooldown_until:
                self.current.type = GestureType.MODE_SWITCH
                self.current.is_active = True
                self.current.start_time = now
                self._mode_cooldown_until = now + self._cfg.gestures.mode_switch_cooldown_sec
                self._pinch_hold_times["mode_switch"] = 0.0
        else:
            self._pinch_hold_times["mode_switch"] = 0.0

        # POINT is the resting state while the index finger drives the cursor,
        # so pinch gestures must also be allowed to start from it.
        idle = (GestureType.NONE, GestureType.POINT)

        # --- Middle Click (thumb-ring) ---
        if self.current.type == GestureType.MIDDLE_CLICK:
            if middle_pinch >= middle_click_release:
                self._pinch_hold_times["middle_click"] = 0.0
                self.current.reset()
        elif middle_pinch <= middle_click_thresh and self.current.type in idle:
            self._pinch_hold_times["middle_click"] += dt
            if self._pinch_hold_times["middle_click"] >= hold_time:
                self.current.type = GestureType.MIDDLE_CLICK
                self.current.is_active = True
                self.current.start_time = now
                self._pinch_hold_times["middle_click"] = 0.0
        else:
            self._pinch_hold_times["middle_click"] = 0.0

        # --- Right Click (thumb-middle) ---
        if self.current.type == GestureType.RIGHT_CLICK:
            if right_pinch >= right_click_release:
                self._pinch_hold_times["right_click"] = 0.0
                self.current.reset()
        elif right_pinch <= right_click_thresh and self.current.type in idle:
            self._pinch_hold_times["right_click"] += dt
            if self._pinch_hold_times["right_click"] >= hold_time:
                self.current.type = GestureType.RIGHT_CLICK
                self.current.is_active = True
                self.current.start_time = now
                self._pinch_hold_times["right_click"] = 0.0
        else:
            self._pinch_hold_times["right_click"] = 0.0

        # --- Left Click / Drag (thumb-index) ---
        if self.current.type in (GestureType.LEFT_CLICK, GestureType.DRAG, GestureType.DOUBLE_CLICK):
            if left_pinch >= release_thresh:
                self._pinch_hold_times["left_click"] = 0.0
                self.current.reset()
            elif self.current.type == GestureType.LEFT_CLICK:
                if self._drag_started:
                    self.current.type = GestureType.DRAG
                    self.current.metadata["drag_start"] = self.current.start_pos
        elif left_pinch <= click_thresh and self.current.type in idle:
            self._pinch_hold_times["left_click"] += dt
            if self._pinch_hold_times["left_click"] >= hold_time:
                # Double-click: second pinch inside the cooldown window.
                # (The old code set DOUBLE_CLICK and then overwrote it with LEFT_CLICK.)
                double_click = (
                    self._click_count >= 1
                    and now - self._last_left_click_time
                    < self._cfg.gestures.double_click_cooldown_sec
                )
                self._last_left_click_time = now
                self.current.is_active = True
                self.current.start_time = now
                self.current.start_pos = landmarks[8][:2].copy()
                self._drag_started = False
                self._pinch_hold_times["left_click"] = 0.0
                if double_click:
                    self.current.type = GestureType.DOUBLE_CLICK
                    self._click_count = 0
                else:
                    self.current.type = GestureType.LEFT_CLICK
                    self._click_count = 1
        else:
            self._pinch_hold_times["left_click"] = 0.0

        # --- Drag movement detection ---
        if self.current.type == GestureType.LEFT_CLICK and self.current.start_pos is not None:
            movement = np.linalg.norm(landmarks[8][:2] - self.current.start_pos)
            if movement > self._cfg.gestures.drag_movement_threshold:
                self._drag_started = True
                self.current.type = GestureType.DRAG
                self.current.metadata["drag_start"] = self.current.start_pos

        # --- Scroll + Swipe (three-finger pinch: thumb + index + middle) ---
        if self._cfg.gestures.scroll_gesture_enabled:
            thumb = landmarks[4]
            index = landmarks[8]
            middle = landmarks[12]
            hand_scale = np.linalg.norm(landmarks[0][:2] - landmarks[9][:2])
            if hand_scale < 1e-6:
                hand_scale = 1.0
            dist_ti = np.linalg.norm(thumb[:2] - index[:2]) / hand_scale
            dist_tm = np.linalg.norm(thumb[:2] - middle[:2]) / hand_scale
            dist_im = np.linalg.norm(index[:2] - middle[:2]) / hand_scale

            three_finger_pinch = (dist_ti < click_thresh and
                dist_tm < click_thresh and
                dist_im < click_thresh * 1.5)

            if three_finger_pinch:
                if self.current.type not in (GestureType.SCROLL, GestureType.SWIPE_LEFT, GestureType.SWIPE_RIGHT):
                    self.current.type = GestureType.SCROLL
                    self.current.is_active = True
                    self.current.start_pos = landmarks[8][:2].copy()
                    self.current.start_time = now
                    self._swipe_cooldown_until = now + self._cfg.gestures.swipe_cooldown_sec
                else:
                    dx = (landmarks[8][0] - self.current.start_pos[0]) * self._cfg.gestures.scroll_sensitivity
                    dy = (self.current.start_pos[1] - landmarks[8][1]) * self._cfg.gestures.scroll_sensitivity

                    if now > self._swipe_cooldown_until and abs(dx) > abs(dy) and abs(dx) > self._cfg.gestures.swipe_speed_threshold:
                        if dx > 0:
                            self.current.type = GestureType.SWIPE_RIGHT
                        else:
                            self.current.type = GestureType.SWIPE_LEFT
                        self.current.is_active = True
                        self.current.start_time = now
                        self.current.metadata["velocity"] = [dx, dy]
                        self._swipe_cooldown_until = now + self._cfg.gestures.swipe_cooldown_sec
                        self.current.start_pos = landmarks[8][:2].copy()
                    else:
                        self.current.type = GestureType.SCROLL
                        self.current.metadata["scroll_dy"] = dy
                        self.current.start_pos = landmarks[8][:2].copy()
            elif self.current.type in (GestureType.SCROLL, GestureType.SWIPE_LEFT, GestureType.SWIPE_RIGHT):
                self.current.reset()

        # --- Open-hand swipe ---
        # Upstream never produced SWIPE_UP/SWIPE_DOWN and the velocity buffer was
        # unused, so open-hand swipes (Alt+Tab / scroll) never fired.
        if self._cfg.gestures.swipe_enabled:
            if self.current.type in (GestureType.SWIPE_UP, GestureType.SWIPE_DOWN):
                # one-shot: drop the state on the next frame
                self.current.reset()
            elif (pose == HandPose.OPEN and self.current.type == GestureType.NONE
                    and self._velocity_buffer):
                disp = np.sum(self._velocity_buffer, axis=0)
                dist = float(np.linalg.norm(disp))
                if (dist >= self._cfg.gestures.swipe_distance_threshold
                        and now > self._swipe_cooldown_until):
                    dx, dy = float(disp[0]), float(disp[1])
                    if abs(dx) >= abs(dy):
                        gtype = GestureType.SWIPE_RIGHT if dx > 0 else GestureType.SWIPE_LEFT
                    else:
                        gtype = GestureType.SWIPE_DOWN if dy > 0 else GestureType.SWIPE_UP
                    self.current.type = gtype
                    self.current.is_active = True
                    self.current.start_time = now
                    self.current.metadata["velocity"] = [dx, dy]
                    self._swipe_cooldown_until = now + self._cfg.gestures.swipe_cooldown_sec
                    self._velocity_buffer.clear()

        # --- Swipe drag (SWIPE_UP/SWIPE_DOWN → DRAG_WINDOW) ---
        if self._cfg.gestures.swipe_drag_enabled:
            if self.current.type in (GestureType.SWIPE_UP, GestureType.SWIPE_DOWN):
                if self.current.type == GestureType.SWIPE_UP:
                    self.current.type = GestureType.DRAG_WINDOW
                    self.current.metadata["drag_dir"] = "up"
                    self.current.metadata["drag_start_pos"] = landmarks[8][:2].copy()
                    self._swipe_drag_active = True
                    self._swipe_drag_start = landmarks[8][:2].copy()
                elif self.current.type == GestureType.SWIPE_DOWN:
                    self.current.type = GestureType.DRAG_WINDOW
                    self.current.metadata["drag_dir"] = "down"
                    self.current.metadata["drag_start_pos"] = landmarks[8][:2].copy()
                    self._swipe_drag_active = True
                    self._swipe_drag_start = landmarks[8][:2].copy()

        # --- Peace Sign ---
        if self._cfg.gestures.peace_enabled and pose == HandPose.PEACE:
            if self.current.type in idle:
                self.current.type = GestureType.PEACE
                self.current.is_active = True
                self.current.start_time = now

        # --- Fist → Escape ---
        # A real fist must be held for fist_escape_hold_sec and must not be a pinch:
        # pinching curls the index finger, which used to be classified as a fist and
        # turned every pinch into ESCAPE.
        pinching = (
            left_pinch <= release_thresh
            or right_pinch <= right_click_release
            or middle_pinch <= middle_click_release
            or mode_pinch <= mode_release
        )
        if pose == HandPose.FIST and not pinching:
            if self._fist_start_time == 0.0:
                self._fist_start_time = now
            if (not self._escape_triggered
                    and now - self._fist_start_time >= self._cfg.gestures.fist_escape_hold_sec
                    and self.current.type in (GestureType.NONE, GestureType.POINT,
                                              GestureType.LEFT_CLICK, GestureType.DRAG,
                                              GestureType.DRAG_WINDOW)):
                self.current.type = GestureType.ESCAPE
                self.current.is_active = True
                self.current.start_time = now
                self._escape_triggered = True
        else:
            self._fist_start_time = 0.0
            if pose != HandPose.FIST:
                self._escape_triggered = False

        # --- Reset escape after triggering ---
        if self.current.type == GestureType.ESCAPE and self._escape_triggered:
            if now - self.current.start_time > 0.5:
                self.current.reset()

        # --- Default: Pointing ---
        if self.current.type == GestureType.NONE and pose in (HandPose.POINTING, HandPose.PARTIAL):
            self.current.type = GestureType.POINT
            self.current.is_active = True

    def _reset_all(self) -> None:
        self.current.reset()
        self._prev_landmarks = None
        self._velocity_buffer.clear()
        self._drag_started = False
        self._pinch_ema.clear()
        self._escape_triggered = False
        self._fist_start_time = 0.0
        self._pinch_hold_times = {
            "left_click": 0.0,
            "right_click": 0.0,
            "middle_click": 0.0,
            "mode_switch": 0.0,
        }
        self._pinch_pressed = {
            "left_click": False,
            "right_click": False,
            "middle_click": False,
            "mode_switch": False,
        }