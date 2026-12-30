"""Input controller: coordinate mapping, gesture state machine, pynput mouse/keyboard emulation."""

from __future__ import annotations

import time
import datetime
from enum import Enum
from typing import Optional, Tuple

import numpy as np
from pynput import mouse, keyboard

from config import get_config
from gestures import GestureRecognizer, GestureType


class Mode(Enum):
    MOUSE = "mouse"
    KEYBOARD = "keyboard"


class ClickState(Enum):
    UP = "up"
    DOWN = "down"
    COOLDOWN = "cooldown"


class InputController:
    """Maps ROI coordinates to screen, manages gesture state machine, drives pynput."""

    def __init__(self) -> None:
        self._cfg = get_config()
        self._mouse = mouse.Controller()
        self._keyboard = keyboard.Controller()

        self._mode = Mode.MOUSE

        # Click state machines
        self._left_state = ClickState.UP
        self._right_state = ClickState.UP
        self._middle_state = ClickState.UP
        self._mode_switch_state = ClickState.UP

        # Timestamps
        self._left_down_time: float = 0.0
        self._right_down_time: float = 0.0
        self._middle_down_time: float = 0.0
        self._mode_switch_time: float = 0.0
        self._last_left_click: float = 0.0
        self._last_right_click: float = 0.0
        self._last_mode_switch: float = 0.0

        # Coordinate lock
        self._locked_pos: Optional[Tuple[int, int]] = None
        self._lock_active: bool = False

        # Smoothed screen position (for locking reference)
        self._screen_pos: Tuple[int, int] = (self._cfg.display.width // 2, self._cfg.display.height // 2)

        # Scroll accumulator (fractional scroll builds up until it crosses 1)
        self._scroll_accumulator: float = 0.0

        # Gesture recognizer
        self._recognizer = GestureRecognizer()
        self._last_swipe_time: float = 0.0
        self._peace_triggered: bool = False
        self._escape_sent: bool = False
        self._double_click_sent: bool = False

    @property
    def mode(self) -> Mode:
        return self._mode

    @property
    def is_keyboard_mode(self) -> bool:
        return self._mode == Mode.KEYBOARD

    @property
    def recognizer(self) -> GestureRecognizer:
        return self._recognizer

    def update(
        self,
        index_tip_roi: Optional[Tuple[float, float]],
        pinch_distances: dict,
        landmarks: Optional[np.ndarray],
        hand_detected: bool,
        timestamp: float,
    ) -> Tuple[int, int]:
        """Process gesture inputs, return current screen (x, y)."""
        now = timestamp

        # 1) Update gesture recognizer
        gesture_state = self._recognizer.update(landmarks, pinch_distances, hand_detected)

        # 2) Map ROI to screen coordinates
        pointer_enabled = self._cfg.gestures.pointer_control_enabled
        if index_tip_roi is not None:
            x_roi, y_roi = index_tip_roi
            screen_x = int(np.interp(x_roi, [0.0, 1.0], [0, self._cfg.display.width - 1]))
            screen_y = int(np.interp(y_roi, [0.0, 1.0], [0, self._cfg.display.height - 1]))
            screen_x = int(np.clip(screen_x, 0, self._cfg.display.width - 1))
            screen_y = int(np.clip(screen_y, 0, self._cfg.display.height - 1))

            if pointer_enabled and not self._lock_active:
                self._screen_pos = (screen_x, screen_y)
                self._mouse.position = (screen_x, screen_y)
        else:
            # No hand detected - maintain last position
            screen_x, screen_y = self._screen_pos

        if not pointer_enabled:
            # The finger does not drive the cursor: gestures act at the user's
            # current cursor position, which the app never moves.
            try:
                px, py = self._mouse.position
                self._screen_pos = (int(px), int(py))
            except Exception:
                pass

        # 3) Handle gestures
        self._handle_gestures(gesture_state, now)

        # 4) Coordinate lock management (only for clicks, NOT drag — cursor must move during drag)
        any_click_active = gesture_state.type == GestureType.LEFT_CLICK and gesture_state.is_active
        if self._cfg.gestures.lock_coordinates_on_pinch and pointer_enabled:
            if any_click_active and not self._lock_active:
                self._lock_active = True
                self._locked_pos = self._screen_pos
                self._mouse.position = self._locked_pos
            elif not any_click_active and self._lock_active:
                self._lock_active = False
                self._locked_pos = None

        return self._screen_pos

    def _handle_gestures(self, gesture_state, now: float) -> None:
        """Execute actions based on recognized gestures."""
        gtype = gesture_state.type
        meta = gesture_state.metadata

        # Left Click / Drag
        if gtype == GestureType.LEFT_CLICK:
            if not gesture_state.is_active:
                return
            # Press on activation
            if self._left_state == ClickState.UP:
                self._mouse.press(mouse.Button.left)
                self._left_state = ClickState.DOWN
                self._left_down_time = now
                self._last_left_click = now

        elif gtype == GestureType.DRAG:
            if self._left_state == ClickState.UP:
                self._mouse.press(mouse.Button.left)
                self._left_state = ClickState.DOWN
                self._left_down_time = now

        # Double Click (one-shot per gesture, like ESCAPE)
        elif gtype == GestureType.DOUBLE_CLICK:
            if gesture_state.is_active and not self._double_click_sent:
                self._double_click_sent = True
                self._mouse.click(mouse.Button.left, 2)
                self._last_left_click = now

        # Right Click
        elif gtype == GestureType.RIGHT_CLICK:
            if gesture_state.is_active:
                if self._right_state == ClickState.UP:
                    self._mouse.press(mouse.Button.right)
                    self._right_state = ClickState.DOWN
                    self._right_down_time = now
                    self._last_right_click = now

        # Middle Click
        elif gtype == GestureType.MIDDLE_CLICK:
            if gesture_state.is_active:
                if self._middle_state == ClickState.UP:
                    self._mouse.press(mouse.Button.middle)
                    self._middle_state = ClickState.DOWN
                    self._middle_down_time = now

        # Release handling for clicks
        if self._left_state == ClickState.DOWN:
            if gtype not in (GestureType.LEFT_CLICK, GestureType.DRAG):
                self._mouse.release(mouse.Button.left)
                self._left_state = ClickState.COOLDOWN

        if self._right_state == ClickState.DOWN:
            if gtype != GestureType.RIGHT_CLICK:
                self._mouse.release(mouse.Button.right)
                self._right_state = ClickState.COOLDOWN

        if hasattr(self, '_middle_state') and self._middle_state == ClickState.DOWN:
            if gtype != GestureType.MIDDLE_CLICK:
                self._mouse.release(mouse.Button.middle)
                self._middle_state = ClickState.COOLDOWN

        # Click cooldowns
        if self._left_state == ClickState.COOLDOWN:
            if now - self._last_left_click >= self._cfg.gestures.click_cooldown_sec:
                self._left_state = ClickState.UP

        if self._right_state == ClickState.COOLDOWN:
            if now - self._last_right_click >= self._cfg.gestures.click_cooldown_sec:
                self._right_state = ClickState.UP

        if hasattr(self, '_middle_state') and self._middle_state == ClickState.COOLDOWN:
            if now - getattr(self, '_middle_down_time', 0) >= self._cfg.gestures.click_cooldown_sec:
                self._middle_state = ClickState.UP

        # Mode Switch
        if gtype == GestureType.MODE_SWITCH:
            if self._mode_switch_state == ClickState.UP:
                self._mode = Mode.KEYBOARD if self._mode == Mode.MOUSE else Mode.MOUSE
                self._mode_switch_state = ClickState.DOWN
                self._last_mode_switch = now
        elif self._mode_switch_state == ClickState.DOWN:
            if now - self._last_mode_switch >= self._cfg.gestures.mode_switch_cooldown_sec:
                self._mode_switch_state = ClickState.UP

        # Scroll
        if gtype == GestureType.SCROLL:
            dy = meta.get("scroll_dy", 0)
            if abs(dy) > self._cfg.gestures.scroll_threshold:
                self._scroll_accumulator += dy
                scroll_amount = int(self._scroll_accumulator)
                if scroll_amount != 0:
                    self._mouse.scroll(0, scroll_amount)
                    self._scroll_accumulator -= scroll_amount
        else:
            self._scroll_accumulator = 0.0

        # Swipe gestures
        if gtype in (GestureType.SWIPE_LEFT, GestureType.SWIPE_RIGHT,
                      GestureType.SWIPE_UP, GestureType.SWIPE_DOWN):
            if now - self._last_swipe_time >= self._cfg.gestures.swipe_cooldown_sec:
                self._execute_swipe_action(gtype)
                self._last_swipe_time = now

        # DRAG_WINDOW (from swipe up/down)
        if gtype == GestureType.DRAG_WINDOW:
            if gesture_state.is_active:
                start_pos = meta.get("drag_start_pos")
                if start_pos is not None:
                    sx, sy = start_pos
                    # Alt+Left click to drag window on X11
                    with self._keyboard.pressed(keyboard.Key.alt):
                        self._mouse.press(mouse.Button.left)
                        self._mouse.position = (int(sx), int(sy))
                        self._middle_state = ClickState.DOWN

        # Escape (from fist) — once per gesture, not on every frame
        if gtype == GestureType.ESCAPE:
            if gesture_state.is_active and not self._escape_sent:
                self._escape_sent = True
                self._mouse.release(mouse.Button.left)
                self._mouse.release(mouse.Button.right)
                self._mouse.release(mouse.Button.middle)
                self._left_state = ClickState.UP
                self._right_state = ClickState.UP
                if hasattr(self, '_middle_state'):
                    self._middle_state = ClickState.UP
                self._keyboard.tap(keyboard.Key.esc)
        else:
            self._escape_sent = False

        if gtype != GestureType.DOUBLE_CLICK:
            self._double_click_sent = False

        # Peace sign - screenshot
        if gtype == GestureType.PEACE:
            if not self._peace_triggered:
                self._take_screenshot()
                self._peace_triggered = True
        else:
            self._peace_triggered = False

    def _execute_swipe_action(self, swipe_type: GestureType) -> None:
        """Map swipe gestures to system actions."""
        if swipe_type == GestureType.SWIPE_LEFT:
            with self._keyboard.pressed(keyboard.Key.alt):
                self._keyboard.tap(keyboard.Key.tab)
        elif swipe_type == GestureType.SWIPE_RIGHT:
            with self._keyboard.pressed(keyboard.Key.alt):
                with self._keyboard.pressed(keyboard.Key.shift):
                    self._keyboard.tap(keyboard.Key.tab)
        elif swipe_type == GestureType.SWIPE_UP:
            if self._cfg.gestures.swipe_drag_enabled:
                self._mouse.release(mouse.Button.left)
                self._mouse.release(mouse.Button.right)
                with self._keyboard.pressed(keyboard.Key.alt):
                    self._mouse.press(mouse.Button.left)
                    self._mouse.move(0, -30)
                    self._mouse.release(mouse.Button.left)
            else:
                self._mouse.scroll(0, 3)
        elif swipe_type == GestureType.SWIPE_DOWN:
            if self._cfg.gestures.swipe_drag_enabled:
                self._mouse.release(mouse.Button.left)
                self._mouse.release(mouse.Button.right)
                with self._keyboard.pressed(keyboard.Key.alt):
                    self._mouse.press(mouse.Button.left)
                    self._mouse.move(0, 30)
                    self._mouse.release(mouse.Button.left)
            else:
                self._mouse.scroll(0, -3)

    def _take_screenshot(self) -> None:
        """Take a screenshot using system tools."""
        import subprocess

        try:
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"screenshot_{timestamp}.png"
            # Try gnome-screenshot first, then spectacle, then scrot
            for cmd in [
                ["gnome-screenshot", "-f", filename],
                ["spectacle", "-b", "-n", "-o", filename],
                ["scrot", filename],
            ]:
                try:
                    subprocess.run(cmd, check=True, timeout=2)
                    print(f"[InputController] Screenshot saved: {filename}")
                    break
                except (subprocess.CalledProcessError, FileNotFoundError):
                    continue
        except Exception as e:
            print(f"[InputController] Screenshot failed: {e}")

    def type_key(self, key: str) -> None:
        """Dispatch a keystroke via pynput."""
        try:
            if key == " ":
                self._keyboard.press(keyboard.Key.space)
                self._keyboard.release(keyboard.Key.space)
            elif key == "\b":
                self._keyboard.press(keyboard.Key.backspace)
                self._keyboard.release(keyboard.Key.backspace)
            elif key == "\n":
                self._keyboard.press(keyboard.Key.enter)
                self._keyboard.release(keyboard.Key.enter)
            else:
                self._keyboard.press(key)
                self._keyboard.release(key)
        except Exception as e:
            print(f"[InputController] Key dispatch error: {e}")

    def get_status(self) -> dict:
        return {
            'mode': self._mode.value,
            'left_state': self._left_state.value,
            'right_state': self._right_state.value,
            'middle_state': self._middle_state.value,
            'mode_switch_state': self._mode_switch_state.value,
            'lock_active': self._lock_active,
            'screen_pos': self._screen_pos,
            'gesture': self._recognizer.current.type.value,
        }