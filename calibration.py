"""Calibration system: ROI definition and screen mapping via homography."""

from __future__ import annotations

import cv2
import numpy as np
from enum import Enum
from typing import List, Optional, Tuple

from config import get_config, Config, save_config


class CalibrationStage(Enum):
    IDLE = "idle"
    # ROI corners (in camera frame)
    ROI_TL = "roi_top_left"
    ROI_TR = "roi_top_right"
    ROI_BR = "roi_bottom_right"
    ROI_BL = "roi_bottom_left"
    # Screen corners (in display coordinates)
    SCREEN_TL = "screen_top_left"
    SCREEN_TR = "screen_top_right"
    SCREEN_BR = "screen_bottom_right"
    SCREEN_BL = "screen_bottom_left"
    COMPLETE = "complete"


class Calibrator:
    """Manages interactive calibration flow."""

    # Order of ROI corners to click
    ROI_STAGES = [
        CalibrationStage.ROI_TL,
        CalibrationStage.ROI_TR,
        CalibrationStage.ROI_BR,
        CalibrationStage.ROI_BL,
    ]

    # Order of screen corners to tap
    SCREEN_STAGES = [
        CalibrationStage.SCREEN_TL,
        CalibrationStage.SCREEN_TR,
        CalibrationStage.SCREEN_BR,
        CalibrationStage.SCREEN_BL,
    ]

    STAGE_INSTRUCTIONS = {
        CalibrationStage.ROI_TL: "Click TOP-LEFT of interaction area",
        CalibrationStage.ROI_TR: "Click TOP-RIGHT of interaction area",
        CalibrationStage.ROI_BR: "Click BOTTOM-RIGHT of interaction area",
        CalibrationStage.ROI_BL: "Click BOTTOM-LEFT of interaction area",
        CalibrationStage.SCREEN_TL: "Tap TOP-LEFT corner of screen",
        CalibrationStage.SCREEN_TR: "Tap TOP-RIGHT corner of screen",
        CalibrationStage.SCREEN_BR: "Tap BOTTOM-RIGHT corner of screen",
        CalibrationStage.SCREEN_BL: "Tap BOTTOM-LEFT corner of screen",
    }

    def __init__(self, config: Config) -> None:
        self._config = config
        self._stage = CalibrationStage.IDLE
        self._roi_corners: List[Tuple[int, int]] = []
        self._screen_corners: List[Tuple[int, int]] = []
        self._current_index: int = 0

    @property
    def stage(self) -> CalibrationStage:
        return self._stage

    @property
    def is_active(self) -> bool:
        return self._stage != CalibrationStage.IDLE

    @property
    def progress(self) -> Tuple[int, int]:
        """Return (completed, total) for current phase."""
        if self._stage in self.ROI_STAGES:
            idx = self.ROI_STAGES.index(self._stage)
            return (idx, len(self.ROI_STAGES))
        elif self._stage in self.SCREEN_STAGES:
            idx = self.SCREEN_STAGES.index(self._stage)
            return (idx, len(self.SCREEN_STAGES))
        return (0, 0)

    @property
    def instruction(self) -> str:
        return self.STAGE_INSTRUCTIONS.get(self._stage, "")

    def start_roi_calibration(self) -> None:
        """Begin ROI corner calibration."""
        self._stage = CalibrationStage.ROI_TL
        self._roi_corners = []
        self._current_index = 0

    def start_screen_calibration(self) -> None:
        """Begin screen corner calibration."""
        self._stage = CalibrationStage.SCREEN_TL
        self._screen_corners = []
        self._current_index = 0

    def cancel(self) -> None:
        """Cancel calibration, discard partial data."""
        self._stage = CalibrationStage.IDLE
        self._roi_corners = []
        self._screen_corners = []
        self._current_index = 0

    def on_camera_click(self, x: int, y: int) -> bool:
        """Register a camera-frame corner click. Returns True if phase complete."""
        if self._stage not in self.ROI_STAGES:
            return False

        self._roi_corners.append((x, y))
        self._current_index += 1

        if self._current_index >= len(self.ROI_STAGES):
            # ROI phase complete
            self._config.calibration.roi_corners = [[x, y] for x, y in self._roi_corners]
            # Auto-advance to screen calibration
            self.start_screen_calibration()
            return True
        else:
            self._stage = self.ROI_STAGES[self._current_index]
            return False

    def on_screen_tap(self, x: int, y: int) -> bool:
        """Register a screen coordinate tap. Returns True if calibration complete."""
        if self._stage not in self.SCREEN_STAGES:
            return False

        self._screen_corners.append((x, y))
        self._current_index += 1

        if self._current_index >= len(self.SCREEN_STAGES):
            # Screen phase complete - compute homography
            self._config.calibration.screen_corners = [[x, y] for x, y in self._screen_corners]
            self._compute_homography()
            save_config(self._config)
            self._stage = CalibrationStage.COMPLETE
            return True
        else:
            self._stage = self.SCREEN_STAGES[self._current_index]
            return False

    def _compute_homography(self) -> None:
        """Compute homography matrix from ROI corners to screen corners."""
        if len(self._roi_corners) == 4 and len(self._screen_corners) == 4:
            src = np.array(self._roi_corners, dtype=np.float32)
            dst = np.array(self._screen_corners, dtype=np.float32)
            H, _ = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
            if H is not None:
                self._config.calibration.homography_matrix = H.flatten().tolist()
                print(f"[Calibrator] Homography computed and saved")

    def get_roi_corners(self) -> List[Tuple[int, int]]:
        return self._roi_corners.copy()

    def get_screen_corners(self) -> List[Tuple[int, int]]:
        return self._screen_corners.copy()

    def get_homography(self) -> Optional[np.ndarray]:
        """Return the computed homography matrix, or None."""
        if self._config.calibration.homography_matrix is not None:
            return np.array(self._config.calibration.homography_matrix, dtype=np.float32).reshape(3, 3)
        return None

    def clear_calibration(self) -> None:
        """Clear saved calibration."""
        self._config.calibration.roi_corners = None
        self._config.calibration.screen_corners = None
        self._config.calibration.homography_matrix = None
        save_config(self._config)