"""Adaptive Conformal Inference (Gibbs and Candes, 2021) for distribution shift."""

from __future__ import annotations

import math

from spreadconformal.errors import DataValidationError


class ACI:
    """Online adaptive miscoverage controller: `alpha_{t+1} = alpha_t + gamma * (alpha - err_t)`."""

    def __init__(
        self,
        alpha: float = 0.10,
        gamma: float = 0.01,
        *,
        alpha_min: float = 0.0,
        alpha_max: float = 0.99,
    ) -> None:
        if not math.isfinite(alpha) or not (0.0 < alpha < 1.0):
            raise DataValidationError(f"alpha must lie in (0, 1); got {alpha}.")
        if not math.isfinite(gamma) or not (0.0 < gamma < 1.0):
            raise DataValidationError(f"gamma must lie in (0, 1); got {gamma}.")
        if (
            not math.isfinite(alpha_min)
            or not math.isfinite(alpha_max)
            or not (0.0 <= alpha_min < alpha_max <= 1.0)
        ):
            raise DataValidationError(
                f"alpha bounds must satisfy 0 <= alpha_min < alpha_max <= 1; "
                f"got ({alpha_min}, {alpha_max})."
            )
        self._alpha = float(alpha)
        self._gamma = float(gamma)
        self._alpha_min = float(alpha_min)
        self._alpha_max = float(alpha_max)
        self._alpha_t = float(alpha)

    @property
    def target_alpha(self) -> float:
        """Return the nominal long-run miscoverage rate `alpha`."""
        return self._alpha

    @property
    def alpha_t(self) -> float:
        """Return the current adaptive miscoverage level `alpha_t`."""
        return self._alpha_t

    def update(self, covered: bool) -> float:
        """Update `alpha_t` after observing coverage outcome `covered` and return new level."""
        err_t = 0.0 if covered else 1.0
        updated = self._alpha_t + self._gamma * (self._alpha - err_t)
        self._alpha_t = float(min(self._alpha_max, max(self._alpha_min, updated)))
        return self._alpha_t

    def reset(self) -> None:
        """Reset adaptive level back to nominal `alpha`."""
        self._alpha_t = self._alpha
