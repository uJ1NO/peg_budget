"""Characteristic quasi-polynomial of a delayed redemption-rate controller.

Setting
-------
A floating-redemption-price stablecoin adjusts its redemption price `P_r` at a rate `r`
set by a controller reading a delayed market price. In calm markets arbitrage pulls the
market price towards the redemption price, a restoring force with gain `beta > 0`. In a
run, momentum selling can dominate arbitrage and the local gain flips sign.

In the panic regime write `beta = -b` with `b > 0`. Working in log price (which also
makes the equilibrium price factor cancel), with total loop delay `d` and PD action on
delayed measurements:

    d p_m / dt     = -beta (p_m - log P_r)   =>  (s - b) E = -b V
    d log P_r / dt = r                       =>  V = -(K_p + K_d s) e^{-s d} E / s

    closed loop:   s^2 - b s - b (K_d s + K_p) e^{-s d} = 0

Substituting `sigma = s / b` collapses every parameter into a single dimensionless
group:

    sigma^2 - sigma - (k_d sigma + k_p) e^{-sigma tau} = 0

    tau = b * d = |beta| * delay,    k_d = K_d,    k_p = K_p / |beta|

Feasibility therefore depends on the product `|beta| * delay` alone.

Scope
-----
Only PD is analysed. Ma & Chen (IEEE TAC 2018, 2021) show that the PID delay margin
coincides with the PD delay margin and that integral action strictly reduces it, so PD
is the optimistic bound for the whole PID family.

Middleton & Miller (IEEE TAC 2007) bound the delay margin of a plant with a single real
unstable pole `p` by `2/p`, tight in this case. Here `p = b`, so `tau = 2` is a wall no
LTI controller of any structure can pass.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

#: Controller-independent delay wall for a single real unstable pole
#: (Middleton & Miller, IEEE TAC 2007). No LTI controller can stabilise beyond this.
TAU_LTI_WALL = 2.0


def char_poly(
    sigma: NDArray[np.complexfloating],
    k_p: NDArray[np.floating] | float,
    k_d: NDArray[np.floating] | float,
    tau: float,
) -> NDArray[np.complexfloating]:
    """Evaluate `Delta(sigma) = sigma^2 - sigma - (k_d sigma + k_p) exp(-sigma tau)`.

    Broadcasting: put `sigma` on the last axis and the gains on a leading axis to
    evaluate a whole contour for many gain pairs at once.
    """
    return sigma**2 - sigma - (k_d * sigma + k_p) * np.exp(-sigma * tau)


def crossing_curve(
    nu: NDArray[np.floating], tau: float
) -> tuple[NDArray[np.floating], NDArray[np.floating]]:
    """Gains placing a closed-loop root exactly on the imaginary axis at `sigma = j nu`.

    Substituting `sigma = j nu` and separating real and imaginary parts gives a 2x2
    linear system in `(k_p, k_d)` whose determinant is `nu`, so the solution is closed
    form and the stability boundary needs no root finding:

        k_p(nu) = -nu^2 cos(nu tau) + nu sin(nu tau)
        k_d(nu) = -cos(nu tau)      - nu sin(nu tau)
    """
    c, s = np.cos(nu * tau), np.sin(nu * tau)
    return -(nu**2) * c + nu * s, -c - nu * s


def rhp_contour(radius: float, n: int) -> NDArray[np.complexfloating]:
    """Boundary of `{Re sigma > 0, |sigma| < radius}`, traversed counter-clockwise.

    The arc runs from `-j radius` through `+radius` to `+j radius`, then the imaginary
    axis closes the loop downwards. On the whole contour `Re sigma >= 0`, so the delay
    factor never exceeds unit modulus and no overflow is possible.
    """
    theta = np.linspace(-np.pi / 2, np.pi / 2, n // 2, endpoint=False)
    arc = radius * np.exp(1j * theta)
    axis = 1j * np.linspace(radius, -radius, n - n // 2)
    return np.concatenate([arc, axis])


def rhp_root_count(
    k_p: NDArray[np.floating],
    k_d: NDArray[np.floating],
    tau: float,
    radius: float = 120.0,
    n_contour: int = 6000,
    chunk: int = 400,
) -> NDArray[np.integer]:
    """Count closed-loop roots with `Re(sigma) > 0`, for each gain pair.

    `Delta` is entire, so by the argument principle its winding number along the
    right-half-plane boundary equals the enclosed zero count exactly. This avoids Pade
    approximation of the delay, which would only give an approximate answer.

    `radius` must enclose all right-half-plane roots. Since `|e^{-sigma tau}| <= 1`
    there, roots satisfy roughly `|sigma| <= |k_d| + sqrt(|k_p|)`, so the default is
    ample for gains within a few tens.
    """
    k_p = np.atleast_1d(np.asarray(k_p, dtype=float)).ravel()
    k_d = np.atleast_1d(np.asarray(k_d, dtype=float)).ravel()
    contour = rhp_contour(radius, n_contour)
    counts = np.empty(k_p.size)

    for lo in range(0, k_p.size, chunk):
        hi = min(lo + chunk, k_p.size)
        values = char_poly(contour[None, :], k_p[lo:hi, None], k_d[lo:hi, None], tau)
        phase = np.unwrap(np.angle(values), axis=1)
        counts[lo:hi] = (phase[:, -1] - phase[:, 0]) / (2 * np.pi)

    return np.rint(counts).astype(int)
