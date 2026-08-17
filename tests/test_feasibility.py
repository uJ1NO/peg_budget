"""The critical delay is claimed in closed form, so it has to be pinned from every side."""

from __future__ import annotations

import numpy as np
import pytest

from pegbudget.core import crossing_curve
from pegbudget.feasibility import (
    TAU_LTI_WALL,
    TAU_STAR,
    critical_tau,
    floating_case_check,
    region_area,
    region_is_nonempty,
    stable_points,
    tau_star_analytic,
)
from pegbudget.oracles import Feed, Report, RunScenario, Verdict, tau_of, verdict


def test_analytic_tau_star_is_one() -> None:
    assert tau_star_analytic() == pytest.approx(1.0)


@pytest.mark.parametrize("tau", [0.2, 0.5, 0.9, 1.5])
def test_crossing_curve_expansion_underpins_the_derivation(tau: float) -> None:
    # tau_star_analytic rests on k_p(nu) = nu^2 (tau - 1) + O(nu^4), whose leading term
    # changes sign at tau = 1. If that expansion is wrong, the whole result is wrong.
    nu = np.array([1e-3, 1e-4])
    k_p, _ = crossing_curve(nu, tau)
    assert np.allclose(k_p, nu**2 * (tau - 1.0), rtol=1e-4)


def test_at_the_critical_delay_the_curve_leaves_the_corner_the_wrong_way() -> None:
    # Exactly at tau = 1 the quadratic term vanishes and the quartic term nu^4 / 3 > 0
    # takes over, so the boundary moves into k_p > 0 and no stabilising gains remain.
    nu = np.array([1e-2, 1e-3])
    k_p, _ = crossing_curve(nu, 1.0)
    assert np.all(k_p > 0)
    assert np.allclose(k_p, nu**4 / 3.0, rtol=1e-3)


def test_stabilising_gains_exist_at_zero_delay() -> None:
    points_p, points_d = stable_points(0.0)
    assert points_p.size > 0
    # The delay-free stabilising set is exactly the quadrant k_p < 0, k_d < -1.
    assert np.all(points_p < 1e-9)
    assert np.all(points_d < -1.0 + 1e-9)


@pytest.mark.slow
@pytest.mark.parametrize(
    ("tau", "expected"),
    [(0.50, True), (0.90, True), (0.98, True), (1.02, False), (1.20, False), (1.80, False)],
)
def test_numerical_region_brackets_the_analytic_wall(tau: float, expected: bool) -> None:
    assert region_is_nonempty(tau) is expected


@pytest.mark.slow
def test_bisection_recovers_the_analytic_wall() -> None:
    assert critical_tau() == pytest.approx(TAU_STAR, abs=0.02)


@pytest.mark.slow
def test_region_area_shrinks_monotonically_towards_the_wall() -> None:
    areas = [region_area(t) for t in (0.1, 0.3, 0.6, 0.9)]
    assert all(later < earlier for earlier, later in zip(areas, areas[1:]))
    assert region_area(1.2) == 0.0


@pytest.mark.slow
def test_floating_formulation_gives_the_same_wall() -> None:
    # A structurally different model: first-order error dynamics, proportional control.
    # Agreement is what makes tau* = 1 look structural rather than model-specific.
    results = floating_case_check()
    assert results[0.5] and results[0.9]
    assert not results[1.1] and not results[1.5]


@pytest.mark.parametrize(
    ("tau", "expected"),
    [
        (0.0, Verdict.FEASIBLE),
        (0.99, Verdict.FEASIBLE),
        (1.0, Verdict.NO_PID),
        (1.99, Verdict.NO_PID),
        (2.0, Verdict.IMPOSSIBLE),
        (30.0, Verdict.IMPOSSIBLE),
    ],
)
def test_verdict_boundaries(tau: float, expected: Verdict) -> None:
    assert verdict(tau) is expected


def test_tau_is_the_product_of_run_speed_and_delay() -> None:
    feed = Feed("test", delay_s=300.0)
    run = RunScenario("test", efold_s=600.0)
    assert tau_of(feed, run) == pytest.approx(0.5)
    assert run.max_delay_s(TAU_STAR) == pytest.approx(600.0)
    assert run.max_delay_s(TAU_LTI_WALL) == pytest.approx(1200.0)


def test_report_says_so_when_a_feed_is_unverified() -> None:
    # Publishing an unverified number as a finding is the main reputational risk here,
    # so the renderer must say so on its own.
    from pegbudget.oracles import Feed

    report = Report(feeds=[Feed("made up", delay_s=1.0, verified=False)])
    assert "unverified" in report.render()
