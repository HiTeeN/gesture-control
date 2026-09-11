"""Test gesture recognition logic."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from gestures import GestureRecognizer, GestureType


def test_gesture_type_enum():
    """Test all gesture types are defined."""
    assert hasattr(GestureType, 'LEFT_CLICK')
    assert hasattr(GestureType, 'RIGHT_CLICK')
    assert hasattr(GestureType, 'MIDDLE_CLICK')
    assert hasattr(GestureType, 'DRAG')
    assert hasattr(GestureType, 'DOUBLE_CLICK')
    assert hasattr(GestureType, 'DRAG_WINDOW')
    assert hasattr(GestureType, 'ESCAPE')


def test_recognizer_init():
    """Test gesture recognizer initializes correctly."""
    recognizer = GestureRecognizer()
    assert recognizer.current.type == GestureType.NONE


def test_state_machine_reset():
    """Test that reset clears the state."""
    recognizer = GestureRecognizer()
    recognizer.current.type = GestureType.LEFT_CLICK
    recognizer.current.is_active = True
    recognizer._reset_all()
    assert recognizer.current.type == GestureType.NONE
    assert recognizer.current.is_active is False
