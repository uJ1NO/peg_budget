"""Translating the dimensionless budget into seconds.

The feasibility result is a bound on `tau = |beta| * delay`. To say anything about a
real protocol, both factors have to come from somewhere:

- `delay` is the *total* loop delay: oracle staleness, plus regime-detection latency,
  plus actuation latency. It is a sum, so every component eats the same budget.
- `1/|beta|` is the e-folding time of the market-versus-redemption price gap when
  nothing opposes it, i.e. how fast a run diverges.

Run speeds marked `verified=True` are from the UST May 2022 caches, two quote
assets, two significant figures. Feed delays are still illustrative. A verdict
on a named protocol needs both sides verified. Do not quote an unverified
figure as a finding.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from pegbudget.episodes import UST_BETA
from pegbudget.feasibility import TAU_LTI_WALL, TAU_STAR


class Verdict(str, Enum):
    """Where a configuration sits relative to the two walls."""

    FEASIBLE = "PID feasible"
    NO_PID = "no PID; another LTI controller conceivable"
    IMPOSSIBLE = "impossible for any LTI controller"

    @property
    def short(self) -> str:
        """Column-width label for tables."""
        return {
            Verdict.FEASIBLE: "feasible",
            Verdict.NO_PID: "no PID",
            Verdict.IMPOSSIBLE: "no LTI at all",
        }[self]


def verdict(tau: float) -> Verdict:
    """Classify a dimensionless delay against the PID and LTI walls."""
    if tau < TAU_STAR:
        return Verdict.FEASIBLE
    if tau < TAU_LTI_WALL:
        return Verdict.NO_PID
    return Verdict.IMPOSSIBLE


@dataclass(frozen=True)
class Feed:
    """A price-feed configuration and the effective staleness a controller sees.

    `delay_s` should be the *effective* worst-case staleness under stress, not the
    advertised best case. A push feed with a one-hour heartbeat and a deviation
    threshold updates quickly while volatility is high, but the guarantee is the
    heartbeat; a TWAP contributes roughly its window.
    """

    name: str
    delay_s: float
    source: str = "illustrative, not verified against contracts"
    verified: bool = False


@dataclass(frozen=True)
class RunScenario:
    """How fast the peg gap diverges when unopposed.

    `window_s` is the averaging horizon the estimate was taken at. It is part
    of the number. Leave it None only for a synthetic test case.
    """

    name: str
    efold_s: float
    window_s: float | None = None
    source: str = "illustrative"
    verified: bool = False

    @property
    def beta_magnitude(self) -> float:
        """`|beta|`, in inverse seconds."""
        return 1.0 / self.efold_s

    def max_delay_s(self, wall: float = TAU_STAR) -> float:
        """Largest total loop delay that stays inside the given wall."""
        return wall / self.beta_magnitude


#: Illustrative feed configurations. Phase 2 replaces these with verified values.
FEEDS: list[Feed] = [
    Feed("Chainlink Data Streams (pull, low latency)", 2.0),
    Feed("Fast push feed, 1-minute heartbeat", 60.0),
    Feed("Uniswap v3 TWAP, 10-minute window", 300.0),
    Feed("Uniswap v3 TWAP, 30-minute window", 900.0),
    Feed("Chainlink 1-hour heartbeat / Maker OSM", 3600.0),
]

def _ust_run(window_s: float) -> RunScenario:
    beta = UST_BETA[window_s]
    minutes = int(window_s // 60)
    return RunScenario(
        name=f"UST May 2022, {minutes} min",
        efold_s=1.0 / beta,
        window_s=window_s,
        source="data.binance.vision 1m, faster of USTBUSD and USTUSDT, 2022-05",
        verified=True,
    )


#: UST May 2022 at the three horizons. Faster of the two quote assets.
RUNS: list[RunScenario] = [_ust_run(w) for w in UST_BETA]


def tau_of(feed: Feed, run: RunScenario) -> float:
    """The dimensionless delay for this feed under this run speed."""
    return feed.delay_s * run.beta_magnitude


@dataclass
class Report:
    """Rendered budget table, kept as data so tests and figures can use it too."""

    tau_star: float = TAU_STAR
    tau_wall: float = TAU_LTI_WALL
    feeds: list[Feed] = field(default_factory=lambda: list(FEEDS))
    runs: list[RunScenario] = field(default_factory=lambda: list(RUNS))

    def budget_lines(self) -> list[str]:
        lines = ["max tolerable total loop delay (oracle + detection + actuation):", ""]
        lines.append(f"{'run speed':<28}{'PID feasible':>16}{'any LTI':>12}")
        for run in self.runs:
            pid = run.max_delay_s(self.tau_star)
            lti = run.max_delay_s(self.tau_wall)
            lines.append(f"{run.name:<28}{pid:>15.0f}s{lti:>11.0f}s")
        return lines

    def verdict_lines(self) -> list[str]:
        width = 26
        lines = [
            "",
            "tau = |beta| * delay, and the resulting verdict:",
            "",
            f"{'feed':<44}{'delay':>8}" + "".join(f"{r.name:>{width}}" for r in self.runs),
        ]
        for feed in self.feeds:
            row = f"{feed.name:<44}{feed.delay_s:>7.0f}s"
            for run in self.runs:
                tau = tau_of(feed, run)
                row += f"{f'tau={tau:.2f}  {verdict(tau).short}':>{width}}"
            lines.append(row)
        lines += [
            "",
            f"  feasible      = {Verdict.FEASIBLE.value}",
            f"  no PID        = {Verdict.NO_PID.value}",
            f"  no LTI at all = {Verdict.IMPOSSIBLE.value}",
        ]
        if not all(f.verified for f in self.feeds):
            lines += [
                "",
                "WARNING: feed delays are illustrative and unverified.",
                "the TWAP rows use the delays listed (half-window). "
                "the UST finding counts a TWAP as its full window: "
                "10 min fits, 30 min does not.",
            ]
        if any(r.verified for r in self.runs):
            lines += [
                "",
                "run speeds marked verified are from cached UST klines; "
                "the window length is part of the number.",
            ]
        if not all(r.verified for r in self.runs):
            lines += ["", "WARNING: some run speeds are unverified."]
        return lines

    def render(self) -> str:
        header = [
            f"critical tau (PD, hence PID), analytic : {self.tau_star:.3f}",
            f"controller-independent LTI wall        : {self.tau_wall:.3f}",
            "",
        ]
        return "\n".join(header + self.budget_lines() + self.verdict_lines())


__all__ = ["FEEDS", "RUNS", "Feed", "Report", "RunScenario", "Verdict", "tau_of", "verdict"]
