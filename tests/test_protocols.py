"""Protocol delays have to match the published sources, and tau has to follow."""

from __future__ import annotations

import pytest

from pegbudget.feasibility import TAU_LTI_WALL
from pegbudget.oracles import FEEDS, RUNS, Report, tau_of, verdict


def _feed(name: str):
    return next(f for f in FEEDS if f.name == name)


def _ust_30():
    return next(r for r in RUNS if r.window_s == 30 * 60.0)


def test_crvusd_is_not_in_the_table() -> None:
    # 600 s in ape-deploy is a different oracle family than the live wstETH market.
    assert all("crv" not in f.name.lower() for f in FEEDS)


def test_sky_osm_hop_is_on_the_chainlog_pip() -> None:
    feed = _feed("Sky OSM")
    assert feed.delay_s == 3600.0
    assert feed.verified
    assert "chainlog.sky.money" in feed.source
    assert "0x81FE72B5A8d1A857d176C3E7d5Bd2679A9B85763" in feed.source
    assert "hop()=3600" in feed.source


def test_aave_eth_usd_heartbeat_is_on_the_feed_list() -> None:
    feed = _feed("Aave v3 ETH/USD heartbeat")
    assert feed.delay_s == 3600.0
    assert feed.verified
    assert "feeds-mainnet.json" in feed.source
    assert "0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419" in feed.source
    assert "heartbeat=3600" in feed.source


def test_no_ethena_row_until_there_is_a_delay_to_quote() -> None:
    assert all("Ethena" not in f.name and "USDe" not in f.name for f in FEEDS)


def test_ust_30min_puts_one_hour_past_the_lti_wall() -> None:
    run = _ust_30()
    hour = tau_of(_feed("Sky OSM"), run)
    assert hour == pytest.approx(3600.0 * 9.3e-4)
    assert hour >= TAU_LTI_WALL
    assert verdict(hour).short == "no LTI at all"
    assert tau_of(_feed("Aave v3 ETH/USD heartbeat"), run) == pytest.approx(hour)


def test_report_says_these_are_not_floating_peg_pids() -> None:
    text = Report().render()
    assert "not a PID on a floating peg" in text
    assert all(f.verified for f in FEEDS)
