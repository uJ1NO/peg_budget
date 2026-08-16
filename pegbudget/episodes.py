"""Historical depegs, measured with the guarded estimator.

`|beta|` is scale-dependent. A number without its window is not a number.
UST May 2022 is the finding: two quote assets, same collapse. USDC March 2023
is shown for comparison and is not a finding — one venue, and USDT was rich
that week.
"""

from __future__ import annotations

from dataclasses import dataclass

from pegbudget.beta import WINDOWS_S, BetaEstimate, scan_beta
from pegbudget.data import Archive, Klines, load_archive

# Faster of the two UST pairs, two significant figures. tests/test_episodes.py
# checks these against the estimator on the committed caches.
UST_BETA: dict[float, float] = {
    30 * 60.0: 9.3e-4,
    60 * 60.0: 3.1e-4,
    120 * 60.0: 2.0e-4,
}


@dataclass(frozen=True)
class Episode:
    """One named collapse, one or more Binance symbols."""

    name: str
    archives: tuple[Archive, ...]
    verified: bool
    source: str
    note: str = ""


UST_MAY_2022 = Episode(
    name="UST May 2022",
    archives=(Archive("USTBUSD", 2022, 5), Archive("USTUSDT", 2022, 5)),
    verified=True,
    source="data.binance.vision 1m klines, USTBUSD and USTUSDT, 2022-05",
    note="two quote assets; published |beta| is the faster of the two",
)

USDC_MAR_2023 = Episode(
    name="USDC Mar 2023",
    archives=(Archive("USDCUSDT", 2023, 3),),
    verified=False,
    source="data.binance.vision 1m klines, USDCUSDT, 2023-03",
    note="one quote asset; USDT traded rich that week",
)

EPISODES: tuple[Episode, ...] = (UST_MAY_2022, USDC_MAR_2023)


def measure_symbol(archive: Archive) -> dict[float, BetaEstimate]:
    """Fastest passing window at each horizon. Raises if a horizon is empty."""
    klines: Klines = load_archive(archive)
    out: dict[float, BetaEstimate] = {}
    for window_s, got in scan_beta(klines.times_s, klines.close).items():
        if got is None:
            raise RuntimeError(f"no estimate for {archive.stem} at {int(window_s)}s")
        out[window_s] = got
    return out


def faster_beta(episode: Episode, window_s: float) -> float:
    """Largest `|beta|` across the episode's symbols at this horizon."""
    return max(measure_symbol(archive)[window_s].beta for archive in episode.archives)


def table_lines() -> list[str]:
    lines = [
        "|beta| from cached 1-minute klines (fastest window that passes the guards):",
        "horizon travels with the number.",
        "",
    ]
    for episode in EPISODES:
        flag = "verified" if episode.verified else "not a finding"
        lines.append(f"  {episode.name}  ({flag})")
        lines.append(f"    {episode.source}")
        if episode.note:
            lines.append(f"    {episode.note}")
        for archive in episode.archives:
            lines.append(f"    {archive.symbol}")
            for window_s in WINDOWS_S:
                got = measure_symbol(archive)[window_s]
                minutes = int(window_s // 60)
                lines.append(
                    f"      {minutes:>3} min  |beta| = {got.beta:.2e} /s   "
                    f"e-fold {got.efold_s / 60:.0f} min   R^2 = {got.r2:.2f}"
                )
        lines.append("")
    return lines


__all__ = [
    "EPISODES",
    "UST_BETA",
    "UST_MAY_2022",
    "USDC_MAR_2023",
    "Episode",
    "faster_beta",
    "measure_symbol",
    "table_lines",
]
