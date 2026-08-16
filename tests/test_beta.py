"""The guards are the claim. A known rate must come back; peg noise must not."""

from __future__ import annotations

import numpy as np
import pytest

from pegbudget.beta import WINDOWS_S, estimate_beta, scan_beta
from pegbudget.data import Archive, caches_present, load_archive


def _exponential_run(
    beta: float,
    hours: float = 4.0,
    gap0: float = 0.01,
    dt: float = 60.0,
) -> tuple[np.ndarray, np.ndarray]:
    n = int(hours * 3600 / dt) + 1
    times = np.arange(n, dtype=np.float64) * dt
    gap = gap0 * np.exp(beta * times)
    price = 1.0 - gap
    return times, price


def test_recovers_a_known_rate() -> None:
    beta = 3.0e-4
    times, price = _exponential_run(beta)
    got = estimate_beta(times, price, window_s=30 * 60.0)
    assert got is not None
    assert got.beta == pytest.approx(beta, rel=1e-3)
    assert got.efold_s == pytest.approx(1.0 / beta, rel=1e-3)
    assert got.r2 == pytest.approx(1.0, abs=1e-9)


def test_pure_exponential_does_not_depend_on_the_window() -> None:
    # Real runs are scale-dependent. A clean exponential must not be.
    beta = 3.0e-4
    times, price = _exponential_run(beta, hours=6.0)
    for window_s, got in scan_beta(times, price, windows_s=WINDOWS_S).items():
        assert got is not None, f"no estimate at {window_s}s"
        assert got.beta == pytest.approx(beta, rel=1e-3)


def test_near_peg_noise_gives_nothing() -> None:
    rng = np.random.default_rng(0)
    times = np.arange(6 * 60, dtype=np.float64) * 60.0
    price = 1.0 + rng.normal(0.0, 5e-5, times.size)
    assert estimate_beta(times, price, window_s=30 * 60.0) is None


def test_tiny_gap_expansion_looks_fast_until_the_floor_cuts_it() -> None:
    # 1e-6 -> 1e-4 in 30 min is a huge log-slope, and still only 1 bp off the peg.
    times = np.arange(31, dtype=np.float64) * 60.0
    gap = np.logspace(-6, -4, times.size)
    price = 1.0 - gap
    slope, _ = np.polyfit(times - times[0], np.log(gap), 1)
    assert slope > 1e-3
    assert estimate_beta(times, price, window_s=30 * 60.0) is None


def test_shrinking_gap_gives_nothing() -> None:
    times, price = _exponential_run(3.0e-4)
    price = 1.0 - (1.0 - price)[::-1]
    assert estimate_beta(times, price, window_s=30 * 60.0) is None


def test_dip_below_the_floor_rejects_the_only_window() -> None:
    times, price = _exponential_run(3.0e-4, hours=0.5)
    gap = 1.0 - price
    gap[10] = 5e-4
    assert estimate_beta(times, 1.0 - gap, window_s=30 * 60.0) is None


@pytest.mark.skipif(not caches_present(), reason="klines not cached")
def test_ust_quote_assets_agree_in_may_2022() -> None:
    # Same collapse, two quote assets. If these diverge, the estimator is fitting noise.
    busd = load_archive(Archive("USTBUSD", 2022, 5))
    usdt = load_archive(Archive("USTUSDT", 2022, 5))
    for window_s in WINDOWS_S:
        a = estimate_beta(busd.times_s, busd.close, window_s)
        b = estimate_beta(usdt.times_s, usdt.close, window_s)
        assert a is not None and b is not None, f"no estimate at {window_s}s"
        assert abs(a.beta - b.beta) / a.beta < 0.05
