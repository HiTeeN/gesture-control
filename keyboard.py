"""Virtual on-screen keyboard: QWERTY layout rendering, hover detection, pinch-to-type dispatch."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np

from config import get_config
from controller import InputController, Mode
from overlay import draw_keyboard_overlay


@dataclass
class Key:
    """Single keyboard key with geometry and label."""
    label: str
    x: int
    y: int
    w: int
    h: int

    def contains(self, px: int, py: int) -> bool:
        return self.x <= px < self.x + self.w and self.y <= py < self.y + self.h


class VirtualKeyboard:
    """Renders QWERTY keyboard overlay, handles hover and pinch-to-type."""

    def __init__(self, input_controller: InputController) -> None:
        self._controller = input_controller
        self._keys: List[Key] = []
        self._hovered_key: Optional[Key] = None
        self._pressed_key: Optional[Key] = None
        self._shift_active: bool = False
        self._caps_lock: bool = False
        self._build_layout()

    def _build_layout(self) -> None:
        """Create Key objects for each key in layout."""
        self._keys.clear()
        cfg = get_config()

        layout = cfg.KEYBOARD_LAYOUT
        total_rows = len(layout)
        max_keys_in_row = max(len(row) for row in layout)

        kb_width = max_keys_in_row * cfg.keyboard.key_width + (max_keys_in_row - 1) * cfg.keyboard.key_gap
        kb_height = total_rows * cfg.keyboard.key_height + (total_rows - 1) * cfg.keyboard.key_gap

        start_x = (cfg.display.width - kb_width) // 2
        start_y = cfg.display.height - kb_height - cfg.keyboard.margin_y

        for row_idx, row in enumerate(layout):
            row_key_count = len(row)
            row_width = row_key_count * cfg.keyboard.key_width + (row_key_count - 1) * cfg.keyboard.key_gap
            row_start_x = (cfg.display.width - row_width) // 2

            for col_idx, label in enumerate(row):
                x = row_start_x + col_idx * (cfg.keyboard.key_width + cfg.keyboard.key_gap)
                y = start_y + row_idx * (cfg.keyboard.key_height + cfg.keyboard.key_gap)

                # Special keys: wider
                w = cfg.keyboard.key_width
                if label == "SPACE":
                    w = cfg.keyboard.key_width * 5
                elif label in ("BACKSPACE", "ENTER", "SHIFT", "CAPS"):
                    w = cfg.keyboard.key_width * 2

                self._keys.append(Key(label, x, y, w, cfg.keyboard.key_height))

    def update_hover(self, screen_x: int, screen_y: int) -> None:
        """Update hovered key based on cursor position."""
        self._hovered_key = None
        for key in self._keys:
            if key.contains(screen_x, screen_y):
                self._hovered_key = key
                break

    def process_pinch(self, pinch_active: bool) -> None:
        """Handle pinch press/release on hovered key."""
        if pinch_active and self._hovered_key is not None:
            if self._pressed_key != self._hovered_key:
                self._pressed_key = self._hovered_key
                self._handle_key_press(self._hovered_key.label)
        elif not pinch_active:
            self._pressed_key = None

    def _handle_key_press(self, key: str) -> None:
        """Process key press with shift/caps logic."""
        if key == "SHIFT":
            self._shift_active = not self._shift_active
        elif key == "CAPS":
            self._caps_lock = not self._caps_lock
        elif key == "SPACE":
            self._controller.type_key(" ")
        elif key == "BACKSPACE":
            self._controller.type_key("\b")
        elif key == "ENTER":
            self._controller.type_key("\n")
        else:
            # Regular character - apply shift/caps
            char = key
            if self._caps_lock ^ self._shift_active:
                char = char.upper()
            else:
                char = char.lower()
            self._controller.type_key(char)

            # Shift is momentary - release after one char
            if self._shift_active:
                self._shift_active = False

    def draw(self, frame: np.ndarray) -> np.ndarray:
        """Render keyboard overlay on frame."""
        if self._controller.mode != Mode.KEYBOARD:
            return frame

        return draw_keyboard_overlay(
            frame,
            self._keys,
            self._hovered_key,
            self._pressed_key,
            self._shift_active,
            self._caps_lock,
        )

    @property
    def hovered_key(self) -> Optional[Key]:
        return self._hovered_key

    @property
    def shift_active(self) -> bool:
        return self._shift_active

    @property
    def caps_lock(self) -> bool:
        return self._caps_lock