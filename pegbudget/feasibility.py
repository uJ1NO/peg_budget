"""Does a stabilising gain pair exist, and up to what delay?

The headline result is `TAU_STAR = 1`: a PD controller, and therefore any PID
controller, can stabilise the panic regime if and only if `|beta| * delay < 1`.
`tau_star_analytic` carries the derivation, `critical_tau` reproduces it numerically,
and `floating_case_check` reproduces it again from a structurally different model.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from pegbudget.core import (
    TAU_LTI_WALL,
    char_poly,
    crossing_curve,
    rhp_contour,
    rhp_root_count,
)

#: Critical dimensionless delay for the PID family. See `tau_star_analytic`.
TAU_STAR = 1.0


def tau_star_analytic() -> float:
    """Return the critical `tau` in closed form, with the derivation.

    At zero delay the quasi-polynomial reduces to `sigma^2 - (1 + k_d) sigma - k_p`, so
    Routh-Hurwitz gives the stabilising quadrant `k_d < -1` and `k_p < 0`, whose corner
    is `(k_p, k_d) = (0, -1)`. The stabilising set stays anchored at that corner as
    delay grows. Expanding the crossing curve about `nu = 0`:

        k_p(nu) = nu^2 (tau - 1) + nu^4 (tau^2/2 - tau^3/6) + O(nu^6)
        k_d(nu) = -1 + nu^2 tau (tau/2 - 1)                 + O(nu^4)

    Stability still requires `k_p < 0`: otherwise `Delta(0) = -k_p <= 0` while
    `Delta(sigma) -> +infinity` along the positive real axis, which forces a real root
    in the right half plane.

    The leading term of `k_p` changes sign at `tau = 1`. Below it the boundary curve
    leaves the corner into `k_p < 0` and encloses a set of stabilising gains; at and
    above it the curve leaves into `k_p > 0` and no stabilising gains remain. At exactly
    `tau = 1` the quadratic term vanishes and the quartic term `nu^4 / 3 > 0` confirms
    the set has already closed.

    Hence `tau* = 1`, that is `|beta| * total_delay < 1`.
    """
    return TAU_STAR


@dataclass(frozen=True)
class GainBox:
    """Rectangle in the dimensionless gain plane, used for mapping and area estimates."""

    k_p_min: float = -60.0
    k_p_max: float = 10.0
    k_d_min: float = -40.0
    k_d_max: float = 5.0
    n: int = 161

    def axes(self) -> tuple[NDArray[np.floating], NDArray[np.floating]]:
        return (
            np.linspace(self.k_p_min, self.k_p_max, self.n),
            np.linspace(self.k_d_min, self.k_d_max, self.n),
        )


def stability_map(
    tau: float, box: GainBox
) -> tuple[NDArray[np.floating], NDArray[np.floating], NDArray[np.integer]]:
    """Right-half-plane root count over a grid. Zero means stable."""
    k_p_axis, k_d_axis = box.axes()
    grid_p, grid_d = np.meshgrid(k_p_axis, k_d_axis)
    counts = rhp_root_count(grid_p.ravel(), grid_d.ravel(), tau).reshape(grid_p.shape)
    return k_p_axis, k_d_axis, counts


# Offsets normal to the crossing curve, as fractions of a local scale.
_PROBE_OFFSETS = np.array([1e-4, 1e-3, 1e-2, 5e-2, 2e-1, 1.0])
_GAIN_LIMIT = 60.0


def _probe_points(
    tau: float, n_curve: int = 1200
) -> tuple[NDArray[np.floating], NDArray[np.floating]]:
    """Candidate gains straddling the stability boundary from both sides.

    A grid search fails near the critical delay: the stabilising set collapses towards
    the corner `(0, -1)` with width `O(nu^2)`, so any fixed grid steps clean over it and
    reports it empty. But the set always has its boundary on the crossing curve, so
    probing across that curve is resolution-free. Offsets are scaled both by a fixed
    scale and by the local arc-length step, which shrinks along with the sliver.
    """
    nu = np.unique(
        np.concatenate(
            [np.geomspace(1e-6, 1.0, n_curve // 2), np.linspace(1.0, 60.0, n_curve // 2)]
        )
    )
    k_p, k_d = crossing_curve(nu, tau)

    d_p, d_d = np.gradient(k_p, nu), np.gradient(k_d, nu)
    norm = np.hypot(d_p, d_d)
    norm[norm == 0] = 1.0
    normal_p, normal_d = -d_d / norm, d_p / norm

    arc_step = np.gradient(nu) * norm
    offsets = np.concatenate([_PROBE_OFFSETS, -_PROBE_OFFSETS])[:, None]

    probe_p, probe_d = [], []
    for scale in (np.maximum(1.0, np.hypot(k_p, k_d)), arc_step):
        probe_p.append((k_p[None, :] + offsets * normal_p[None, :] * scale[None, :]).ravel())
        probe_d.append((k_d[None, :] + offsets * normal_d[None, :] * scale[None, :]).ravel())

    probe_p, probe_d = np.concatenate(probe_p), np.concatenate(probe_d)
    keep = (np.abs(probe_p) <= _GAIN_LIMIT) & (np.abs(probe_d) <= _GAIN_LIMIT)
    return probe_p[keep], probe_d[keep]


def stable_points(tau: float) -> tuple[NDArray[np.floating], NDArray[np.floating]]:
    """Gain pairs that stabilise the panic-regime loop at this dimensionless delay."""
    probe_p, probe_d = _probe_points(tau)
    stable = rhp_root_count(probe_p, probe_d, tau) == 0
    return probe_p[stable], probe_d[stable]


def region_is_nonempty(tau: float) -> bool:
    """Whether any stabilising PD gain pair exists at this dimensionless delay."""
    return stable_points(tau)[0].size > 0


def region_area(tau: float) -> float:
    """Area of the stabilising set in the dimensionless gain plane.

    Measured on a grid zoomed to the set's own bounding box, so it stays meaningful as
    the set collapses over several orders of magnitude.
    """
    points_p, points_d = stable_points(tau)
    if points_p.size == 0:
        return 0.0
    box = zoom_box(points_p, points_d, n=121)
    k_p_axis, k_d_axis, counts = stability_map(tau, box)
    cell = (k_p_axis[1] - k_p_axis[0]) * (k_d_axis[1] - k_d_axis[0])
    return float((counts == 0).sum() * cell)


def zoom_box(
    k_p: NDArray[np.floating], k_d: NDArray[np.floating], n: int = 141
) -> GainBox:
    """Padded bounding box of a set of gains.

    The padding is purely relative. An absolute floor would swamp the box once the
    stabilising set collapses near the critical delay, leaving the set unresolved by any
    fixed grid drawn inside it.
    """
    span_p, span_d = float(np.ptp(k_p)), float(np.ptp(k_d))
    pad_p = 0.3 * span_p if span_p > 0 else max(0.05 * abs(float(k_p[0])), 1e-6)
    pad_d = 0.3 * span_d if span_d > 0 else max(0.05 * abs(float(k_d[0])), 1e-6)
    return GainBox(
        k_p_min=float(k_p.min()) - pad_p,
        k_p_max=float(k_p.max()) + pad_p,
        k_d_min=float(k_d.min()) - pad_d,
        k_d_max=float(k_d.max()) + pad_d,
        n=n,
    )


def critical_tau(lo: float = 0.0, hi: float = TAU_LTI_WALL, iterations: int = 12) -> float:
    """Bisect for the largest `tau` admitting a stabilising PD controller.

    An independent numerical route to `tau_star_analytic`. Expect agreement to about
    one part in a thousand; the residual is the probe resolution near the collapse.
    """
    if not region_is_nonempty(lo):
        raise RuntimeError("no stabilising gains even at zero delay; the model is wrong")
    if region_is_nonempty(hi):
        return hi
    for _ in range(iterations):
        mid = 0.5 * (lo + hi)
        if region_is_nonempty(mid):
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def floating_case_check(taus: tuple[float, ...] = (0.5, 0.9, 1.1, 1.5)) -> dict[float, bool]:
    """Reproduce `tau* = 1` from a structurally different model.

    Tracking the protocol's own redemption price instead of a fixed dollar anchor gives
    *first-order* error dynamics, so the loop becomes proportional control of an
    unstable first-order plant:

        e_dot = b e + K_p e(t - delay)   =>   sigma - 1 - k_p e^{-sigma tau} = 0

    Imaginary-axis crossings require `tan(nu tau) = nu` with `k_p = -1 / cos(nu tau)`.
    Since `tan(nu tau) ~ nu tau` near the origin, a positive solution exists only while
    `tau < 1`. Same wall, entirely different algebra, which is why the result looks
    structural rather than an artifact of one modelling choice.
    """
    results: dict[float, bool] = {}
    contour = rhp_contour(400.0, 20000)
    k_p = -np.geomspace(1e-3, 1e4, 4000)
    for tau in taus:
        values = contour[None, :] - 1.0 - k_p[:, None] * np.exp(-contour[None, :] * tau)
        phase = np.unwrap(np.angle(values), axis=1)
        counts = np.rint((phase[:, -1] - phase[:, 0]) / (2 * np.pi)).astype(int)
        results[tau] = bool((counts == 0).any())
    return results


__all__ = [
    "TAU_LTI_WALL",
    "TAU_STAR",
    "GainBox",
    "char_poly",
    "crossing_curve",
    "critical_tau",
    "floating_case_check",
    "region_area",
    "region_is_nonempty",
    "stability_map",
    "stable_points",
    "tau_star_analytic",
    "zoom_box",
]
