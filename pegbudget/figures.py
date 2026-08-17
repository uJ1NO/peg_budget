"""Figure generation. Every figure is regenerated from scratch by `scripts/reproduce.py`."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from pegbudget.feasibility import (
    TAU_LTI_WALL,
    TAU_STAR,
    GainBox,
    crossing_curve,
    region_area,
    stability_map,
    stable_points,
    zoom_box,
)
from pegbudget.oracles import FEEDS, RUNS

FIGURE_DIR = Path(__file__).resolve().parent.parent / "figures"

_STABLE = "#2b7a4b"
_BOUNDARY = "crimson"


def stability_regions(taus: list[float], path: Path | None = None) -> Path:
    """Stabilising gain sets at several delays, each on its own zoomed axes."""
    fig, axes = plt.subplots(1, len(taus), figsize=(4.0 * len(taus), 4.2))
    for ax, tau in zip(np.atleast_1d(axes), taus):
        points_p, points_d = stable_points(tau)
        box = zoom_box(points_p, points_d, n=181) if points_p.size else GainBox(-8, 2, -8, 2, 121)

        k_p_axis, k_d_axis, counts = stability_map(tau, box)
        if (counts == 0).any():
            ax.contourf(
                k_p_axis, k_d_axis, (counts == 0).astype(float),
                levels=[0.5, 1.5], colors=[_STABLE],
            )
        ax.contour(
            k_p_axis, k_d_axis, counts, levels=np.arange(0.5, 8), colors="0.78", linewidths=0.6
        )

        nu = np.linspace(1e-4, 60.0, 40000)
        curve_p, curve_d = crossing_curve(nu, tau)
        ax.plot(curve_p, curve_d, color=_BOUNDARY, lw=1.0, label="root on imaginary axis")

        ax.set_title(f"$\\tau = {tau:.2f}$   (area {region_area(tau):.3g})")
        ax.set_xlabel("$k_p = K_p / |\\beta|$")
        ax.set_ylabel("$k_d = K_d$")
        ax.set_xlim(box.k_p_min, box.k_p_max)
        ax.set_ylim(box.k_d_min, box.k_d_max)
        ax.grid(alpha=0.2)

    np.atleast_1d(axes)[0].legend(loc="best", fontsize=8)
    fig.suptitle(
        "Stabilising PD gains in the panic regime ($\\beta<0$); green is stable. "
        f"Axes are rescaled per panel: the set collapses and vanishes at $\\tau^*={TAU_STAR:.0f}$",
        fontsize=11,
    )
    fig.tight_layout()
    path = path or FIGURE_DIR / "stability_regions.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def window_closes(n_points: int = 22, path: Path | None = None) -> Path:
    """Area of the stabilising set as the dimensionless delay grows.

    An empty set has no logarithm, so those delays are drawn as crosses on a floor line
    rather than clamped into the curve, where they would read as merely small.

    Exactly at `tau = 1` the measured area is around `1e-10` rather than zero. That is
    probe resolution at the boundary, not a real stabilising set, and it is left visible
    rather than cleaned up: the analytic result is the claim, and this figure shows how
    the numerics approach it.
    """
    taus = np.linspace(0.0, 1.4 * TAU_STAR, n_points)
    areas = np.array([region_area(t) for t in taus])
    nonempty = areas > 0
    floor = areas[nonempty].min() / 30.0

    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    ax.semilogy(taus[nonempty], areas[nonempty], "o-", color=_STABLE, ms=3.5, label="area > 0")
    ax.semilogy(
        taus[~nonempty], np.full((~nonempty).sum(), floor), "x", color="0.45", ms=6,
        label="no stabilising gains exist",
    )
    ax.axvline(
        TAU_STAR, color=_BOUNDARY, ls="--", label=f"$\\tau^*={TAU_STAR:.0f}$ (PD, hence PID)"
    )
    ax.axvline(TAU_LTI_WALL, color="k", ls=":", label=f"$\\tau={TAU_LTI_WALL:.0f}$ (any LTI)")
    ax.set_xlim(-0.05, TAU_LTI_WALL + 0.1)
    ax.set_xlabel(r"$\tau = |\beta| \times$ total loop delay")
    ax.set_ylabel("area of stabilising gain set")
    ax.set_title(
        "The stabilising set collapses by more than ten orders of magnitude "
        "as $\\tau \\to \\tau^*$",
        fontsize=11.5,
    )
    ax.grid(alpha=0.25, which="both")
    ax.legend(fontsize=8.5, loc="lower left")
    fig.tight_layout()
    path = path or FIGURE_DIR / "window_closes.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def operating_plane(path: Path | None = None) -> Path:
    """Run speed against total loop delay, with the two walls and real feed latencies."""
    efold = np.logspace(np.log10(30), np.log10(7200), 400)
    delay = np.logspace(0, np.log10(7200), 400)
    grid_e, grid_d = np.meshgrid(efold, delay)
    tau = grid_d / grid_e

    fig, ax = plt.subplots(figsize=(7.4, 5.4))
    ax.contourf(
        grid_e, grid_d, tau,
        levels=[0, TAU_STAR, TAU_LTI_WALL, 1e9],
        colors=["#c9e6d2", "#ffe0b2", "#f2b8b5"],
    )
    # Label positions are pinned on their own contour, away from the crowded lower-left
    # corner where the feed annotations sit.
    for level, label, colour, at in (
        (TAU_STAR, f"$\\tau^*={TAU_STAR:.0f}$", _BOUNDARY, (3000.0, 3000.0)),
        (TAU_LTI_WALL, f"$\\tau={TAU_LTI_WALL:.0f}$", "k", (700.0, 1400.0)),
    ):
        contours = ax.contour(grid_e, grid_d, tau, levels=[level], colors=[colour], linewidths=1.6)
        ax.clabel(contours, fmt={level: label}, fontsize=10, manual=[at])

    seen_delay: dict[float, int] = {}
    for feed in FEEDS:
        ax.axhline(feed.delay_s, color="0.35", lw=0.7, ls="--")
        n = seen_delay.get(feed.delay_s, 0)
        seen_delay[feed.delay_s] = n + 1
        x = efold[0] * (1.05 * (8**n))
        ax.text(x, feed.delay_s * 1.06, feed.name, fontsize=7.5, color="0.2")

    ust_30 = next(run for run in RUNS if run.window_s == 30 * 60.0)
    ax.axvline(ust_30.efold_s, color="0.25", lw=0.8, ls=":")
    ax.text(
        ust_30.efold_s * 1.08,
        8.0,
        ust_30.name,
        fontsize=7.5,
        color="0.2",
        rotation=90,
        va="bottom",
    )

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("run e-folding time $1/|\\beta|$  (s)   \u2190 faster run")
    ax.set_ylabel("total loop delay: oracle + detection + actuation  (s)")
    ax.set_title(
        "Where a redemption-rate controller can survive a run\n"
        "green: PID feasible    amber: no PID, another LTI conceivable    red: impossible for any LTI",
        fontsize=10.5,
    )
    fig.tight_layout()
    path = path or FIGURE_DIR / "operating_plane.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def generate_all() -> list[Path]:
    FIGURE_DIR.mkdir(exist_ok=True)
    return [
        stability_regions([0.0, 0.15, 0.4, 0.9]),
        window_closes(),
        operating_plane(),
    ]


__all__ = ["FIGURE_DIR", "generate_all", "operating_plane", "stability_regions", "window_closes"]
