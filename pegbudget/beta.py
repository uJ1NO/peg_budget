"""Estimate |beta| from a price series.

The first version of this took the steepest rolling slope of log|p - 1| and
reported peaks at prices around 0.9999. That is the noise floor: as the gap
goes to zero, its log blows up. A window is used only if

- the gap stays above `GAP_FLOOR` (20 bps) for the whole window,
- the gap is larger at the end than at the start,
- a log-linear fit has R^2 at least `MIN_R2`.

|beta| is the slope of log(gap) against time in seconds. It is scale-dependent
on real runs, so the window length has to travel with every number.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

GAP_FLOOR = 0.002
MIN_R2 = 0.8
MIN_POINTS = 10
# Accept a slightly short window so a missing bar does not drop the sample.
MIN_SPAN_FRAC = 0.9

WINDOWS_S: tuple[float, ...] = (30 * 60.0, 60 * 60.0, 120 * 60.0)


@dataclass(frozen=True)
class BetaEstimate:
    """Fastest window that passed the guards, for one horizon."""

    beta: float
    efold_s: float
    window_s: float
    r2: float
    t_start: float
    t_end: float
    n: int


def _r2(y: NDArray[np.floating], yhat: NDArray[np.floating]) -> float:
    resid = y - yhat
    total = y - np.mean(y)
    ss_res = float(np.dot(resid, resid))
    ss_tot = float(np.dot(total, total))
    if ss_tot <= 0.0:
        return 0.0
    return 1.0 - ss_res / ss_tot


def _window_ends(times_s: NDArray[np.floating], window_s: float) -> list[tuple[int, int]]:
    """Sliding windows by time, not by bar count. Two pointers, one pass."""
    n = int(times_s.size)
    ends: list[tuple[int, int]] = []
    j = 0
    for i in range(n):
        target = float(times_s[i]) + window_s
        while j + 1 < n and float(times_s[j + 1]) <= target:
            j += 1
        if j <= i:
            continue
        span = float(times_s[j]) - float(times_s[i])
        if span < MIN_SPAN_FRAC * window_s:
            continue
        if j - i + 1 < MIN_POINTS:
            continue
        ends.append((i, j))
    return ends


def estimate_beta(
    times_s: NDArray[np.floating],
    price: NDArray[np.floating],
    window_s: float,
    *,
    peg: float = 1.0,
    gap_floor: float = GAP_FLOOR,
    min_r2: float = MIN_R2,
) -> BetaEstimate | None:
    """Return the fastest expanding window of length `window_s`, or None."""
    if times_s.size != price.size:
        raise ValueError("times_s and price must have the same length")
    if times_s.size == 0:
        return None

    gap = np.abs(price - peg)
    best: BetaEstimate | None = None

    for i, j in _window_ends(times_s, window_s):
        sl = slice(i, j + 1)
        window_gap = gap[sl]
        if float(np.min(window_gap)) < gap_floor:
            continue
        if float(window_gap[-1]) <= float(window_gap[0]):
            continue
        t = times_s[sl] - times_s[i]
        y = np.log(window_gap)
        slope, intercept = np.polyfit(t, y, 1)
        if slope <= 0.0:
            continue
        fitted = intercept + slope * t
        r2 = _r2(y, fitted)
        if r2 < min_r2:
            continue
        if best is not None and slope <= best.beta:
            continue
        best = BetaEstimate(
            beta=float(slope),
            efold_s=1.0 / float(slope),
            window_s=window_s,
            r2=float(r2),
            t_start=float(times_s[i]),
            t_end=float(times_s[j]),
            n=j - i + 1,
        )
    return best


def scan_beta(
    times_s: NDArray[np.floating],
    price: NDArray[np.floating],
    windows_s: tuple[float, ...] = WINDOWS_S,
    **kwargs: float,
) -> dict[float, BetaEstimate | None]:
    """`|beta|` at each horizon. Missing horizons are None, not omitted."""
    return {w: estimate_beta(times_s, price, w, **kwargs) for w in windows_s}


__all__ = [
    "GAP_FLOOR",
    "MIN_R2",
    "WINDOWS_S",
    "BetaEstimate",
    "estimate_beta",
    "scan_beta",
]
