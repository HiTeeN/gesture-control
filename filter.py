"""One Euro Filter for 2D coordinate smoothing.

Reference: "One Euro Filter" by Casiez et al. (2012)
Adapted for 2D cursor smoothing with adaptive cutoff frequency.
"""

from __future__ import annotations

import numpy as np
from typing import Tuple


# Default values (can be overridden by config at instantiation)
DEFAULT_MIN_CUTOFF = 0.5
DEFAULT_BETA = 0.007
DEFAULT_D_CUTOFF = 1.0


class OneEuroFilter:
    """1D One Euro Filter implementation."""

    def __init__(
        self,
        min_cutoff: float = DEFAULT_MIN_CUTOFF,
        beta: float = DEFAULT_BETA,
        d_cutoff: float = DEFAULT_D_CUTOFF,
    ) -> None:
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff

        self._x_prev: float | None = None
        self._dx_prev: float = 0.0
        self._t_prev: float | None = None

    def _alpha(self, cutoff: float, dt: float) -> float:
        """Exponential smoothing factor."""
        tau = 1.0 / (2.0 * np.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, x: float, t: float) -> float:
        """Filter a single value at timestamp t (seconds)."""
        if self._t_prev is None:
            self._t_prev = t
            self._x_prev = x
            return x

        dt = t - self._t_prev
        if dt <= 0.0:
            return self._x_prev if self._x_prev is not None else x

        # Derivative estimation
        dx = (x - self._x_prev) / dt
        dx_hat = self._dx_prev + self._alpha(self.d_cutoff, dt) * (dx - self._dx_prev)

        # Adaptive cutoff
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)

        # Filter signal
        alpha = self._alpha(cutoff, dt)
        x_hat = self._x_prev + alpha * (x - self._x_prev)

        # Update state
        self._x_prev = x_hat
        self._dx_prev = dx_hat
        self._t_prev = t

        return x_hat

    def reset(self) -> None:
        """Reset filter state."""
        self._x_prev = None
        self._dx_prev = 0.0
        self._t_prev = None


class OneEuroFilter2D:
    """2D One Euro Filter for (x, y) coordinate smoothing."""

    def __init__(
        self,
        min_cutoff: float = DEFAULT_MIN_CUTOFF,
        beta: float = DEFAULT_BETA,
        d_cutoff: float = DEFAULT_D_CUTOFF,
    ) -> None:
        self._fx = OneEuroFilter(min_cutoff, beta, d_cutoff)
        self._fy = OneEuroFilter(min_cutoff, beta, d_cutoff)

    def __call__(self, x: float, y: float, t: float) -> Tuple[float, float]:
        """Filter 2D coordinates at timestamp t (seconds)."""
        return (self._fx(x, t), self._fy(y, t))

    def filter_array(self, pt: np.ndarray, t: float) -> np.ndarray:
        """Filter a 2-element numpy array [x, y]."""
        x, y = self(pt[0], pt[1], t)
        return np.array([x, y], dtype=np.float32)

    def reset(self) -> None:
        """Reset both axis filters."""
        self._fx.reset()
        self._fy.reset()

    @property
    def last_value(self) -> Tuple[float, float] | None:
        """Get last filtered value without updating."""
        if self._fx._x_prev is None or self._fy._x_prev is None:
            return None
        return (self._fx._x_prev, self._fy._x_prev)