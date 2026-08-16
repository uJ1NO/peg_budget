"""Published |beta| has to match the estimator, and the two UST pairs have to agree."""

from __future__ import annotations

import pytest

from pegbudget.beta import WINDOWS_S
from pegbudget.data import caches_present
from pegbudget.episodes import UST_BETA, UST_MAY_2022, faster_beta, measure_symbol
from pegbudget.feasibility import TAU_STAR
from pegbudget.oracles import FEEDS, RUNS, Report, tau_of, verdict


pytestmark = pytest.mark.skipif(not caches_present(), reason="klines not cached")


def test_published_ust_betas_match_the_faster_pair() -> None:
    for window_s, published in UST_BETA.items():
        got = faster_beta(UST_MAY_2022, window_s)
        assert got == pytest.approx(published, rel=0.05)


def test_ust_quote_assets_agree() -> None:
    busd, usdt = UST_MAY_2022.archives
    for window_s in WINDOWS_S:
        a = measure_symbol(busd)[window_s]
        b = measure_symbol(usdt)[window_s]
        assert abs(a.beta - b.beta) / a.beta < 0.05


def test_ust_is_slower_on_longer_windows() -> None:
    # Real runs are scale-dependent. If this flattens, the published range is wrong.
    betas = [UST_BETA[w] for w in (30 * 60.0, 60 * 60.0, 120 * 60.0)]
    assert betas[0] > betas[1] > betas[2]


def test_ten_minute_twap_fits_thirty_minute_does_not() -> None:
    # TWAP counted as its full window, which is what the Feed docstring says.
    run = next(r for r in RUNS if r.window_s == 30 * 60.0)
    assert run.verified
    assert 10 * 60.0 * run.beta_magnitude < TAU_STAR
    assert 30 * 60.0 * run.beta_magnitude >= TAU_STAR


def test_report_runs_are_the_verified_ust_horizons() -> None:
    assert [r.window_s for r in RUNS] == list(UST_BETA)
    assert all(r.verified for r in RUNS)


def test_report_still_warns_about_unverified_feeds() -> None:
    text = Report().render()
    assert "unverified" in text
    assert not all(f.verified for f in FEEDS)


def test_illustrative_ten_minute_twap_is_inside_the_ust_30_wall() -> None:
    run = next(r for r in RUNS if r.window_s == 30 * 60.0)
    feed = next(f for f in FEEDS if "10-minute" in f.name)
    assert verdict(tau_of(feed, run)).short == "feasible"
