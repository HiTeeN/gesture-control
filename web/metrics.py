"""MetricsCollector: stores rolling history for chart rendering."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Dict


@dataclass
class MetricsCollector:
    """Collects and aggregates metrics over time windows."""

    history_seconds: int = 60
    emit_interval: float = 1.0

    _fps_samples: deque = field(default_factory=lambda: deque(maxlen=1800))
    _latency_samples: deque = field(default_factory=lambda: deque(maxlen=1800))
    _quality_samples: deque = field(default_factory=lambda: deque(maxlen=1800))
    _hand_detected_samples: deque = field(default_factory=lambda: deque(maxlen=1800))

    _fps_by_second: deque = field(default_factory=lambda: deque(maxlen=60))
    _latency_by_second: deque = field(default_factory=lambda: deque(maxlen=60))
    _quality_by_second: deque = field(default_factory=lambda: deque(maxlen=60))
    _hand_rate_by_second: deque = field(default_factory=lambda: deque(maxlen=60))

    _last_emit_time: float = field(default=0.0, init=False)
    _current_second_bucket: Dict[str, list] = field(default_factory=dict, init=False)

    def __post_init__(self):
        self._reset_bucket()

    def _reset_bucket(self):
        self._current_second_bucket = {
            "fps": [],
            "latency": [],
            "quality": [],
            "hand_detected": [],
        }

    def sample(self, metrics: dict) -> None:
        """Add one frame's metrics."""
        self._fps_samples.append(metrics.get("fps", 0))
        self._latency_samples.append(metrics.get("latency_ms", 0))
        self._quality_samples.append(metrics.get("detection_quality", 0))
        self._hand_detected_samples.append(1.0 if metrics.get("hand_detected") else 0.0)

        bucket = self._current_second_bucket
        bucket["fps"].append(metrics.get("fps", 0))
        bucket["latency"].append(metrics.get("latency_ms", 0))
        bucket["quality"].append(metrics.get("detection_quality", 0))
        bucket["hand_detected"].append(1.0 if metrics.get("hand_detected") else 0.0)

    def should_emit(self) -> bool:
        """Return True if 1 second has elapsed since last emit."""
        now = time.time()
        if now - self._last_emit_time >= self.emit_interval:
            return True
        return False

    def flush_bucket(self) -> dict:
        """Flush current second bucket into history. Returns aggregated dict."""
        import numpy as np

        bucket = self._current_second_bucket
        self._last_emit_time = time.time()

        def _safe_mean(lst):
            return float(np.mean(lst)) if lst else 0.0

        agg = {
            "fps_avg": _safe_mean(bucket["fps"]),
            "latency_avg": _safe_mean(bucket["latency"]),
            "quality_avg": _safe_mean(bucket["quality"]),
            "hand_detection_rate": _safe_mean(bucket["hand_detected"]),
            "timestamp": time.time(),
        }

        self._fps_by_second.append(agg["fps_avg"])
        self._latency_by_second.append(agg["latency_avg"])
        self._quality_by_second.append(agg["quality_avg"])
        self._hand_rate_by_second.append(agg["hand_detection_rate"])

        self._reset_bucket()
        return agg

    def get_chart_data(self) -> dict:
        """Return all history arrays for chart rendering."""
        return {
            "fps_history": list(self._fps_by_second),
            "latency_history": list(self._latency_by_second),
            "quality_history": list(self._quality_by_second),
            "hand_rate_history": list(self._hand_rate_by_second),
        }
