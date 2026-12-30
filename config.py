"""Configuration loader with YAML support and dataclass-based schema."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

import yaml


CONFIG_DIR = Path.home() / ".gesture_control"
CONFIG_PATH = CONFIG_DIR / "config.yaml"


@dataclass
class DisplayConfig:
    width: int = 1366
    height: int = 768


@dataclass
class CameraConfig:
    device: int | str = 0
    width: int = 640
    height: int = 480
    target_fps: int = 30
    buffer_size: int = 1
    exposure: Optional[int] = -6
    white_balance_temp: Optional[int] = 4500
    auto_exposure: bool = False
    auto_white_balance: bool = False
    backend: str = "any"
    auto_detect: bool = True


@dataclass
class ROIConfig:
    x_ratio: float = 0.2
    y_ratio: float = 0.2
    width_ratio: float = 0.6
    height_ratio: float = 0.6


@dataclass
class CalibrationConfig:
    roi_corners: Optional[list[list[int]]] = None
    screen_corners: Optional[list[list[int]]] = None
    homography_matrix: Optional[list[float]] = None


@dataclass
class MediaPipeConfig:
    min_detection_confidence: float = 0.3
    min_presence_confidence: float = 0.3
    min_tracking_confidence: float = 0.3
    max_num_hands: int = 2


@dataclass
class PreprocessingConfig:
    enable_clahe: bool = True
    clahe_clip_limit: float = 2.0
    clahe_tile_grid: list[int] = field(default_factory=lambda: [8, 8])
    enable_bilateral: bool = True
    bilateral_d: int = 5
    bilateral_sigma_color: float = 50.0
    bilateral_sigma_space: float = 50.0
    enable_bg_subtraction: bool = True
    bg_history: int = 500
    bg_var_threshold: float = 50.0
    bg_learning_rate: float = 0.01


@dataclass
class GesturesConfig:
    # Unified thresholds (deprecated, kept for backward compat)
    pinch_click_threshold: float = 0.06
    pinch_release_threshold: float = 0.09
    pinch_middle_click_threshold: float = 0.06
    pinch_middle_click_release: float = 0.09
    pinch_mode_switch_threshold: float = 0.06
    pinch_mode_switch_release: float = 0.09
    # Per-finger click thresholds
    left_click_threshold: float = 0.06
    left_click_release: float = 0.09
    right_click_threshold: float = 0.07
    right_click_release: float = 0.10
    middle_click_threshold: float = 0.06
    middle_click_release: float = 0.09
    click_cooldown_sec: float = 0.25
    double_click_cooldown_sec: float = 0.35
    mode_switch_cooldown_sec: float = 0.5
    lock_coordinates_on_pinch: bool = True
    drag_movement_threshold: float = 0.015
    scroll_gesture_enabled: bool = True
    scroll_sensitivity: float = 15.0
    scroll_threshold: float = 0.03
    swipe_enabled: bool = True
    swipe_speed_threshold: float = 0.02
    swipe_cooldown_sec: float = 1.0
    swipe_drag_enabled: bool = False
    swipe_distance_threshold: float = 0.15
    swipe_drag_threshold: float = 0.02
    peace_enabled: bool = True
    pinch_ema_alpha: float = 0.35
    pinch_hold_time: float = 0.08
    fist_escape_hold_sec: float = 0.5
    pointer_control_enabled: bool = True


@dataclass
class OneEuroConfig:
    min_cutoff: float = 0.5
    beta: float = 0.007
    d_cutoff: float = 1.0


@dataclass
class KeyboardConfig:
    key_width: int = 55
    key_height: int = 55
    key_gap: int = 5
    margin_x: int = 20
    margin_y: int = 20
    bg_alpha: float = 0.85
    hover_alpha: float = 0.5
    text_scale: float = 0.7
    text_thickness: int = 2


@dataclass
class HUDConfig:
    enabled: bool = True
    font_scale: float = 0.5
    font_thickness: int = 1
    show_detection_quality: bool = True
    show_latency: bool = True
    show_gesture_state: bool = True
    show_dot: bool = True
    show_trail: bool = True


@dataclass
class LoggingConfig:
    level: str = "INFO"
    file: bool = True
    console: bool = True


@dataclass
class Config:
    display: DisplayConfig = field(default_factory=DisplayConfig)
    camera: CameraConfig = field(default_factory=CameraConfig)
    roi: ROIConfig = field(default_factory=ROIConfig)
    calibration: CalibrationConfig = field(default_factory=CalibrationConfig)
    mediapipe: MediaPipeConfig = field(default_factory=MediaPipeConfig)
    preprocessing: PreprocessingConfig = field(default_factory=PreprocessingConfig)
    gestures: GesturesConfig = field(default_factory=GesturesConfig)
    one_euro: OneEuroConfig = field(default_factory=OneEuroConfig)
    keyboard: KeyboardConfig = field(default_factory=KeyboardConfig)
    hud: HUDConfig = field(default_factory=HUDConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    # Backward-compat properties for existing code
    @property
    def SCREEN_WIDTH(self) -> int:
        return self.display.width

    @property
    def SCREEN_HEIGHT(self) -> int:
        return self.display.height

    @property
    def CAMERA_INDEX(self) -> int | str:
        return self.camera.device

    @property
    def CAMERA_WIDTH(self) -> int:
        return self.camera.width

    @property
    def CAMERA_HEIGHT(self) -> int:
        return self.camera.height

    @property
    def CAMERA_BACKEND(self) -> str:
        return self.camera.backend

    @property
    def TARGET_FPS(self) -> int:
        return self.camera.target_fps

    @property
    def ROI_X_RATIO(self) -> float:
        return self.roi.x_ratio

    @property
    def ROI_Y_RATIO(self) -> float:
        return self.roi.y_ratio

    @property
    def ROI_WIDTH_RATIO(self) -> float:
        return self.roi.width_ratio

    @property
    def ROI_HEIGHT_RATIO(self) -> float:
        return self.roi.height_ratio

    @property
    def HAND_SCALE_REF_LANDMARKS(self) -> tuple[int, int]:
        return (0, 9)

    @property
    def PINCH_CLICK_THRESHOLD(self) -> float:
        return self.gestures.pinch_click_threshold

    @property
    def PINCH_RELEASE_THRESHOLD(self) -> float:
        return self.gestures.pinch_release_threshold

    @property
    def PINCH_MODE_SWITCH_THRESHOLD(self) -> float:
        return self.gestures.pinch_mode_switch_threshold

    @property
    def PINCH_MODE_SWITCH_RELEASE(self) -> float:
        return self.gestures.pinch_mode_switch_release

    @property
    def CLICK_COOLDOWN_SEC(self) -> float:
        return self.gestures.click_cooldown_sec

    @property
    def MODE_SWITCH_COOLDOWN_SEC(self) -> float:
        return self.gestures.mode_switch_cooldown_sec

    @property
    def ONE_EURO_MIN_CUTOFF(self) -> float:
        return self.one_euro.min_cutoff

    @property
    def ONE_EURO_BETA(self) -> float:
        return self.one_euro.beta

    @property
    def ONE_EURO_D_CUTOFF(self) -> float:
        return self.one_euro.d_cutoff

    @property
    def LOCK_COORDINATES_ON_PINCH(self) -> bool:
        return self.gestures.lock_coordinates_on_pinch

    @property
    def KEYBOARD_KEY_WIDTH(self) -> int:
        return self.keyboard.key_width

    @property
    def KEYBOARD_KEY_HEIGHT(self) -> int:
        return self.keyboard.key_height

    @property
    def KEYBOARD_KEY_GAP(self) -> int:
        return self.keyboard.key_gap

    @property
    def KEYBOARD_MARGIN_X(self) -> int:
        return self.keyboard.margin_x

    @property
    def KEYBOARD_MARGIN_Y(self) -> int:
        return self.keyboard.margin_y

    @property
    def KEYBOARD_BG_ALPHA(self) -> float:
        return self.keyboard.bg_alpha

    @property
    def KEYBOARD_HOVER_ALPHA(self) -> float:
        return self.keyboard.hover_alpha

    @property
    def KEYBOARD_TEXT_SCALE(self) -> float:
        return self.keyboard.text_scale

    @property
    def KEYBOARD_TEXT_THICKNESS(self) -> int:
        return self.keyboard.text_thickness

    @property
    def KEYBOARD_LAYOUT(self) -> tuple[tuple[str, ...], ...]:
        return (
            ("Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"),
            ("A", "S", "D", "F", "G", "H", "J", "K", "L"),
            ("Z", "X", "C", "V", "B", "N", "M", ",", ".", "?"),
            ("SPACE", "BACKSPACE", "ENTER", "SHIFT", "CAPS"),
        )

    @property
    def MP_MAX_NUM_HANDS(self) -> int:
        return self.mediapipe.max_num_hands

    @property
    def MP_MIN_DETECTION_CONFIDENCE(self) -> float:
        return self.mediapipe.min_detection_confidence

    @property
    def MP_MIN_TRACKING_CONFIDENCE(self) -> float:
        return self.mediapipe.min_tracking_confidence

    @property
    def LM_WRIST(self) -> int:
        return 0

    @property
    def LM_THUMB_TIP(self) -> int:
        return 4

    @property
    def LM_INDEX_TIP(self) -> int:
        return 8

    @property
    def LM_MIDDLE_TIP(self) -> int:
        return 12

    @property
    def LM_RING_TIP(self) -> int:
        return 16

    @property
    def LM_PINKY_TIP(self) -> int:
        return 20

    @property
    def LM_INDEX_MCP(self) -> int:
        return 5

    @property
    def LM_MIDDLE_MCP(self) -> int:
        return 9


_config_instance: Optional[Config] = None


def load_config() -> Config:
    """Load config from YAML, falling back to defaults."""
    global _config_instance

    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r") as f:
                data = yaml.safe_load(f) or {}
            _config_instance = _dict_to_config(data)
            logging.getLogger("gesture_control").info(f"Loaded config from {CONFIG_PATH}")
        except Exception as e:
            logging.getLogger("gesture_control").warning(f"Failed to load config: {e}, using defaults")
            _config_instance = Config()
    else:
        _config_instance = Config()
        save_config(_config_instance)  # Create default file
        logging.getLogger("gesture_control").info(f"Created default config at {CONFIG_PATH}")

    return _config_instance


def _dict_to_config(data: dict) -> Config:
    """Convert nested dict to Config dataclass."""
    return Config(
        display=DisplayConfig(**data.get("display", {})),
        camera=CameraConfig(**data.get("camera", {})),
        roi=ROIConfig(**data.get("roi", {})),
        calibration=CalibrationConfig(**data.get("calibration", {})),
        mediapipe=MediaPipeConfig(**data.get("mediapipe", {})),
        preprocessing=PreprocessingConfig(**data.get("preprocessing", {})),
        gestures=GesturesConfig(**data.get("gestures", {})),
        one_euro=OneEuroConfig(**data.get("one_euro", {})),
        keyboard=KeyboardConfig(**data.get("keyboard", {})),
        hud=HUDConfig(**data.get("hud", {})),
        logging=LoggingConfig(**data.get("logging", {})),
    )


def save_config(config: Config) -> None:
    """Save config to YAML file."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        yaml.dump(asdict(config), f, default_flow_style=False, sort_keys=False)


def get_config() -> Config:
    """Get the global config instance, loading if necessary."""
    global _config_instance
    if _config_instance is None:
        _config_instance = load_config()
    return _config_instance


def setup_logging(config: Optional[Config] = None) -> logging.Logger:
    """Configure logging based on config."""
    if config is None:
        config = get_config()

    logger = logging.getLogger("gesture_control")
    logger.setLevel(getattr(logging, config.logging.level.upper(), logging.INFO))
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    if config.logging.console:
        ch = logging.StreamHandler()
        ch.setFormatter(fmt)
        logger.addHandler(ch)

    if config.logging.file:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(CONFIG_DIR / "gesture.log")
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    return logger