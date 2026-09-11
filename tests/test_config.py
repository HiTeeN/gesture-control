"""Test configuration loading and defaults."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import get_config, GesturesConfig, CameraConfig


def test_default_gesture_thresholds():
    """Test that gesture thresholds are within expected ranges."""
    cfg = get_config()
    g = cfg.gestures
    assert 0 < g.left_click_threshold < g.left_click_release
    assert 0 < g.right_click_threshold < g.right_click_release
    assert 0 < g.middle_click_threshold < g.middle_click_release


def test_pinch_hold_time():
    """Test pinch hold time is positive."""
    cfg = get_config()
    assert cfg.gestures.pinch_hold_time > 0


def test_camera_config():
    """Test camera config has valid defaults."""
    cfg = get_config()
    c = cfg.camera
    assert c.width > 0
    assert c.height > 0
    assert c.target_fps > 0


def test_ema_alpha_range():
    """Test EMA alpha is between 0 and 1."""
    cfg = get_config()
    assert 0 <= cfg.gestures.pinch_ema_alpha <= 1
