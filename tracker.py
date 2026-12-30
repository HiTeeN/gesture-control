"""Vision tracking pipeline: camera capture, MediaPipe HandLandmarker, ROI mapping, hand-scale normalization."""

from __future__ import annotations

import time
import cv2
import numpy as np
from typing import Optional, Tuple, Dict, Any
from pathlib import Path

from mediapipe.tasks.python.vision import HandLandmarker, HandLandmarkerOptions, RunningMode
from mediapipe.tasks.python import BaseOptions
from mediapipe import Image, ImageFormat

from config import get_config
from filter import OneEuroFilter2D


MODEL_PATH = str(Path(__file__).parent / "hand_landmarker.task")


class VisionTracker:
    """Handles camera capture, hand detection, and landmark extraction with ROI/scale normalization."""

    def __init__(self) -> None:
        self._cfg = get_config()
        self._cap: Optional[cv2.VideoCapture] = None
        self._landmarker: Optional[HandLandmarker] = None
        self._timestamp_ms: int = 0

        # ROI in pixel coordinates (set after first frame or from calibration)
        self._roi_x: int = 0
        self._roi_y: int = 0
        self._roi_w: int = 0
        self._roi_h: int = 0
        self._use_homography: bool = False
        self._homography: Optional[np.ndarray] = None

        # Preprocessing
        self._clahe = cv2.createCLAHE(
            clipLimit=self._cfg.preprocessing.clahe_clip_limit,
            tileGridSize=tuple(self._cfg.preprocessing.clahe_tile_grid),
        )
        self._bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=self._cfg.preprocessing.bg_history,
            varThreshold=self._cfg.preprocessing.bg_var_threshold,
            detectShadows=False,
        )
        self._bg_learning_rate = self._cfg.preprocessing.bg_learning_rate
        self._kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))

        # Smoothing filter for index fingertip
        self._filter = OneEuroFilter2D(
            min_cutoff=self._cfg.one_euro.min_cutoff,
            beta=self._cfg.one_euro.beta,
            d_cutoff=self._cfg.one_euro.d_cutoff,
        )

        # EMA for pinch distances (alpha: 0.0 = no change, 1.0 = instant)
        self._pinch_ema_alpha = 0.35
        self._pinch_ema: dict[str, float] = {}
        self._pinch_initialized: dict[str, bool] = {}

        # FPS tracking
        self._prev_time: float = 0.0
        self._fps: float = 0.0

        # Latest results
        self._latest_landmarks: Optional[np.ndarray] = None
        self._latest_hand_scale: float = 1.0
        self._hand_detected: bool = False
        self._detection_quality: float = 0.0

    def _resolve_device(self, preferred) -> int | str:
        """Auto-detect cameras: prefer DroidCam, fall back to preferred device."""
        import glob as _glob

        droidcam = None
        fallback = None

        for path in sorted(_glob.glob("/dev/video*")):
            dev = path.split("/")[-1]
            try:
                with open(f"/sys/class/video4linux/{dev}/name") as f:
                    name = f.read().strip()
            except Exception:
                continue
            if "droidcam" in name.lower() or "android" in name.lower():
                droidcam = path
            elif fallback is None:
                fallback = path

        if droidcam:
            print(f"[VisionTracker] Auto-detected DroidCam: {droidcam}")
            return droidcam
        if fallback:
            print(f"[VisionTracker] Auto-detected camera: {fallback}")
            return fallback
        print(f"[VisionTracker] No auto-detect, using configured: {preferred}")
        return preferred

    def start(self) -> bool:
        """Initialize camera and MediaPipe HandLandmarker. Returns True on success."""
        device = self._cfg.camera.device

        # Auto-detect: scan /dev/video* and prefer DroidCam if enabled
        if self._cfg.camera.auto_detect:
            device = self._resolve_device(device)

        # Camera with V4L2 low-latency buffer, backend selection from config
        # Try configured backend first, then fall back to default
        backend = getattr(cv2, f"CAP_{self._cfg.camera.backend.upper()}", None)
        if backend is not None:
            self._cap = cv2.VideoCapture(device, backend)
        else:
            self._cap = cv2.VideoCapture(device)
        
        if not self._cap.isOpened():
            # Fall back to default backend if configured one fails
            self._cap = cv2.VideoCapture(device)

        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._cfg.camera.width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._cfg.camera.height)
        self._cap.set(cv2.CAP_PROP_FPS, self._cfg.camera.target_fps)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, self._cfg.camera.buffer_size)

        # Manual camera controls
        if self._cfg.camera.auto_exposure is False and hasattr(cv2, "CAP_PROP_AUTO_EXPOSURE"):
            self._cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
            if self._cfg.camera.exposure is not None:
                self._cap.set(cv2.CAP_PROP_EXPOSURE, self._cfg.camera.exposure)
        if self._cfg.camera.auto_white_balance is False and hasattr(cv2, "CAP_PROP_AUTO_WB"):
            self._cap.set(cv2.CAP_PROP_AUTO_WB, 0)
            if self._cfg.camera.white_balance_temp is not None:
                self._cap.set(cv2.CAP_PROP_WB_TEMPERATURE, self._cfg.camera.white_balance_temp)

        actual_w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        actual_fps = self._cap.get(cv2.CAP_PROP_FPS)
        print(f"[VisionTracker] Camera opened: {actual_w}x{actual_h} @ {actual_fps:.0f} FPS")

        # Load calibration if available
        if self._cfg.calibration.homography_matrix is not None:
            self._homography = np.array(self._cfg.calibration.homography_matrix, dtype=np.float32).reshape(3, 3)
            self._use_homography = True
            print("[VisionTracker] Loaded homography from calibration")

        # MediaPipe HandLandmarker (VIDEO mode for synchronous processing)
        options = HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=RunningMode.VIDEO,
            num_hands=self._cfg.mediapipe.max_num_hands,
            min_hand_detection_confidence=self._cfg.mediapipe.min_detection_confidence,
            min_hand_presence_confidence=self._cfg.mediapipe.min_presence_confidence,
            min_tracking_confidence=self._cfg.mediapipe.min_tracking_confidence,
        )
        self._landmarker = HandLandmarker.create_from_options(options)
        print("[VisionTracker] HandLandmarker initialized (VIDEO mode)")

        # Warm-up: read first frame to initialize ROI
        ret, frame = self._cap.read()
        if not ret:
            raise RuntimeError("Failed to read initial frame from camera")
        self._init_roi(frame.shape[1], frame.shape[0])

        self._prev_time = time.perf_counter()
        self._timestamp_ms = 0
        return True

    def _init_roi(self, frame_w: int, frame_h: int) -> None:
        """Calculate ROI pixel coordinates from ratios."""
        if self._cfg.calibration.roi_corners is not None:
            corners = np.array(self._cfg.calibration.roi_corners, dtype=np.int32)
            x_coords = corners[:, 0]
            y_coords = corners[:, 1]
            self._roi_x = int(x_coords.min())
            self._roi_y = int(y_coords.min())
            self._roi_w = int(x_coords.max() - x_coords.min())
            self._roi_h = int(y_coords.max() - y_coords.min())
        else:
            self._roi_x = int(frame_w * self._cfg.roi.x_ratio)
            self._roi_y = int(frame_h * self._cfg.roi.y_ratio)
            self._roi_w = int(frame_w * self._cfg.roi.width_ratio)
            self._roi_h = int(frame_h * self._cfg.roi.height_ratio)

    def update_roi(self) -> None:
        """Re-read ROI from config (call after calibration)."""
        actual_w = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH)) if self._cap else 640
        actual_h = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) if self._cap else 480
        self._init_roi(actual_w, actual_h)

    def stop(self) -> None:
        """Release resources."""
        if self._landmarker:
            self._landmarker.close()
            self._landmarker = None
        if self._cap:
            self._cap.release()
            self._cap = None

    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        """Read and flip frame. Returns (success, frame)."""
        if not self._cap:
            return False, None
        ret, frame = self._cap.read()
        if not ret:
            return False, None
        frame = cv2.flip(frame, 1)
        return True, frame

    def _preprocess(self, frame: np.ndarray) -> np.ndarray:
        """Apply preprocessing pipeline: bilateral filter -> CLAHE -> background subtraction."""
        processed = frame

        if self._cfg.preprocessing.enable_bilateral:
            processed = cv2.bilateralFilter(
                processed,
                self._cfg.preprocessing.bilateral_d,
                self._cfg.preprocessing.bilateral_sigma_color,
                self._cfg.preprocessing.bilateral_sigma_space,
            )

        if self._cfg.preprocessing.enable_clahe:
            lab = cv2.cvtColor(processed, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            l = self._clahe.apply(l)
            processed = cv2.merge([l, a, b])
            processed = cv2.cvtColor(processed, cv2.COLOR_LAB2BGR)

        if self._cfg.preprocessing.enable_bg_subtraction:
            fg_mask = self._bg_subtractor.apply(processed, learningRate=self._bg_learning_rate)
            fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, self._kernel)
            fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, self._kernel)
            processed = cv2.bitwise_and(processed, processed, mask=fg_mask)

        return processed

    def process(self, frame: np.ndarray) -> Dict[str, Any]:
        """Process frame: detect hands, extract landmarks, compute hand scale."""
        h, w = frame.shape[:2]

        # Preprocess
        processed = self._preprocess(frame)

        # Convert to MediaPipe Image
        rgb = cv2.cvtColor(processed, cv2.COLOR_BGR2RGB)
        mp_image = Image(image_format=ImageFormat.SRGB, data=rgb)

        # Detect (VIDEO mode requires timestamp in ms)
        result = self._landmarker.detect_for_video(mp_image, self._timestamp_ms)
        self._timestamp_ms = int(time.perf_counter() * 1000)

        self._hand_detected = False
        self._detection_quality = 0.0
        landmarks = None
        hand_scale = 1.0
        index_tip_roi = None
        pinch_distances = {}

        if result.hand_landmarks:
            hand_lms = result.hand_landmarks[0]
            handedness = result.handedness[0] if result.handedness else None

            # Quality check on handedness confidence
            if handedness and handedness[0].score >= 0.5:
                self._hand_detected = True
                self._detection_quality = handedness[0].score

                # Extract normalized landmarks (21, 3)
                lms = np.array(
                    [[lm.x, lm.y, lm.z] for lm in hand_lms],
                    dtype=np.float32,
                )
                landmarks = lms
                self._latest_landmarks = lms

                # Hand scale: wrist (0) to middle MCP (9)
                wrist = lms[0]
                middle_mcp = lms[9]
                hand_scale = np.linalg.norm(wrist[:2] - middle_mcp[:2])
                if hand_scale < 1e-6:
                    hand_scale = 1.0
                self._latest_hand_scale = hand_scale

                # Index fingertip in ROI-normalized coordinates [0,1]
                idx_tip = lms[8]
                if self._use_homography and self._homography is not None:
                    # Use homography for calibrated mapping
                    pt = np.array([idx_tip[0] * w, idx_tip[1] * h, 1.0], dtype=np.float32)
                    mapped = self._homography @ pt
                    if mapped[2] != 0:
                        mapped_x = mapped[0] / mapped[2]
                        mapped_y = mapped[1] / mapped[2]
                        index_tip_roi = (mapped_x / self._cfg.display.width, mapped_y / self._cfg.display.height)
                    else:
                        index_tip_roi = None
                else:
                    # Standard ROI normalization
                    ix_roi = (idx_tip[0] * w - self._roi_x) / self._roi_w
                    iy_roi = (idx_tip[1] * h - self._roi_y) / self._roi_h
                    index_tip_roi = (np.clip(ix_roi, 0.0, 1.0), np.clip(iy_roi, 0.0, 1.0))

                # Pinch distances (normalized by hand_scale)
                thumb = lms[4]
                middle = lms[12]
                ring = lms[16]
                pinky = lms[20]

                raw_pinch = {
                    "left_click": np.linalg.norm(thumb[:2] - idx_tip[:2]) / hand_scale,
                    "right_click": np.linalg.norm(thumb[:2] - middle[:2]) / hand_scale,
                    "middle_click": np.linalg.norm(thumb[:2] - ring[:2]) / hand_scale,
                    "mode_switch": np.linalg.norm(thumb[:2] - pinky[:2]) / hand_scale,
                }

                # EMA smoothing for smoother gesture transitions
                pinch_distances = {}
                for key, raw_val in raw_pinch.items():
                    if key not in self._pinch_ema:
                        self._pinch_ema[key] = raw_val
                        self._pinch_initialized[key] = True
                    else:
                        self._pinch_ema[key] = self._pinch_ema_alpha * raw_val + (1 - self._pinch_ema_alpha) * self._pinch_ema[key]
                    pinch_distances[key] = self._pinch_ema[key]
            else:
                self._detection_quality = handedness[0].score if handedness else 0.0

        # Update FPS
        now = time.perf_counter()
        dt = now - self._prev_time
        if dt > 0:
            self._fps = 1.0 / dt
        self._prev_time = now

        return {
            "landmarks": landmarks,
            "hand_scale": hand_scale,
            "index_tip_roi": index_tip_roi,
            "pinch_distances": pinch_distances,
            "fps": self._fps,
            "hand_detected": self._hand_detected,
            "detection_quality": self._detection_quality,
        }

    def draw_debug(self, frame: np.ndarray, data: Dict[str, Any]) -> np.ndarray:
        """Draw ROI box, landmarks, and HUD on frame."""
        h, w = frame.shape[:2]

        # ROI rectangle
        if self._cfg.calibration.roi_corners is not None:
            corners = np.array(self._cfg.calibration.roi_corners, dtype=np.int32)
            cv2.polylines(frame, [corners], True, (100, 149, 237), 2)
        else:
            cv2.rectangle(
                frame,
                (self._roi_x, self._roi_y),
                (self._roi_x + self._roi_w, self._roi_y + self._roi_h),
                (100, 149, 237),
                2,
            )

        # Landmarks
        if data["landmarks"] is not None:
            lms = data["landmarks"]
            for i, (x, y, _) in enumerate(lms):
                px, py = int(x * w), int(y * h)
                cv2.circle(frame, (px, py), 4, (100, 149, 237), -1)
                if i in (4, 12, 20):
                    cv2.circle(frame, (px, py), 6, (80, 110, 200), 2)

            # Draw connections
            connections = [
                (0, 1), (1, 2), (2, 3), (3, 4),
                (0, 5), (5, 6), (6, 7), (7, 8),
                (5, 9), (9, 10), (10, 11), (11, 12),
                (9, 13), (13, 14), (14, 15), (15, 16),
                (13, 17), (17, 18), (18, 19), (19, 20),
                (0, 17), (5, 9), (9, 13), (13, 17),
            ]
            for start, end in connections:
                p1 = (int(lms[start][0] * w), int(lms[start][1] * h))
                p2 = (int(lms[end][0] * w), int(lms[end][1] * h))
                cv2.line(frame, p1, p2, (0, 0, 0), 1)

        # Pinch distance text
        y_off = 30
        for name, dist in data.get("pinch_distances", {}).items():
            cv2.putText(
                frame,
                f"{name}: {dist:.3f}",
                (10, y_off),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1,
            )
            y_off += 20

        # FPS
        cv2.putText(
            frame,
            f"FPS: {data['fps']:.1f}",
            (w - 120, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 0),
            2,
        )

        # Detection quality
        if self._cfg.hud.show_detection_quality:
            q = data.get("detection_quality", 0)
            color = (0, 200, 255) if q > 0.6 else (80, 140, 230) if q > 0.3 else (100, 149, 237)
            cv2.putText(
                frame,
                f"Quality: {q:.0%}",
                (10, h - 20),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                1,
            )

        return frame

    @property
    def roi_bounds(self) -> Tuple[int, int, int, int]:
        """Return (x, y, w, h) of ROI in pixels."""
        return self._roi_x, self._roi_y, self._roi_w, self._roi_h

    @property
    def filter(self) -> OneEuroFilter2D:
        return self._filter

    def reset_filter(self) -> None:
        self._filter.reset()

    @property
    def homography(self) -> Optional[np.ndarray]:
        return self._homography

    @homography.setter
    def homography(self, H: Optional[np.ndarray]) -> None:
        self._homography = H
        self._use_homography = H is not None