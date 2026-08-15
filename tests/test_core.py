"""The root counter and the stability boundary must agree with results known in closed form.

Without these the numerics are unfalsifiable, so this is the load-bearing test file.
"""

from __future__ import annotations

import numpy as np
import pytest

from pegbudget.core import char_poly, crossing_curve, rhp_contour, rhp_root_count


# At zero delay the quasi-polynomial collapses to a quadratic,
#     Delta(sigma) = sigma^2 - (1 + k_d) sigma - k_p,
# so Routh-Hurwitz gives stability exactly when k_d < -1 and k_p < 0, and the number of
# right-half-plane roots is known for every other case too.
@pytest.mark.parametrize(
    ("k_p", "k_d", "expected"),
    [
        (-1.0, -2.0, 0),
        (-5.0, -3.0, 0),
        (-0.25, -1.5, 0),
        (+1.0, -2.0, 1),
        (-1.0, +0.5, 2),
        (+1.0, +0.5, 1),
    ],
)
def test_root_count_matches_routh_hurwitz_at_zero_delay(k_p: float, k_d: float, expected: int) -> None:
    got = int(rhp_root_count(np.array([k_p]), np.array([k_d]), 0.0)[0])
    assert got == expected


def test_crossing_curve_is_the_routh_hurwitz_boundary_at_zero_delay() -> None:
    nu = np.linspace(0.05, 10.0, 50)
    k_p, k_d = crossing_curve(nu, 0.0)
    assert np.allclose(k_d, -1.0)
    assert np.allclose(k_p, -(nu**2))


@pytest.mark.parametrize("tau", [0.2, 0.6, 1.0, 1.7])
@pytest.mark.parametrize("nu", [0.5, 1.5, 3.0, 12.0])
def test_crossing_curve_places_a_root_on_the_imaginary_axis(tau: float, nu: float) -> None:
    k_p, k_d = crossing_curve(np.array([nu]), tau)
    residual = abs(char_poly(np.array([1j * nu]), k_p, k_d, tau)[0])
    assert residual < 1e-9


def test_contour_stays_in_the_closed_right_half_plane() -> None:
    # Guarantees the delay factor never exceeds unit modulus, so no overflow is possible.
    contour = rhp_contour(120.0, 4000)
    assert contour.real.min() > -1e-9
    assert np.all(np.abs(np.exp(-contour * 2.0)) <= 1.0 + 1e-12)


def test_root_count_is_insensitive_to_contour_discretisation() -> None:
    k_p, k_d = np.array([-2.0, -0.5, 3.0]), np.array([-3.0, -1.2, -2.0])
    coarse = rhp_root_count(k_p, k_d, 0.4, n_contour=4000)
    fine = rhp_root_count(k_p, k_d, 0.4, n_contour=16000)
    assert np.array_equal(coarse, fine)


def test_root_count_is_insensitive_to_contour_radius() -> None:
    k_p, k_d = np.array([-2.0, -0.5, 3.0]), np.array([-3.0, -1.2, -2.0])
    assert np.array_equal(
        rhp_root_count(k_p, k_d, 0.4, radius=80.0),
        rhp_root_count(k_p, k_d, 0.4, radius=200.0),
    )
