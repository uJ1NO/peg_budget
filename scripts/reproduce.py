#!/usr/bin/env python3
"""Regenerate every number and figure in this repository from scratch.

    python scripts/reproduce.py            # full run, a few minutes
    python scripts/reproduce.py --quick    # skip the numerical sweeps
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Keep matplotlib's cache inside the repo so a fresh clone does not warn on first import.
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".mplcache"))

from pegbudget.beta import WINDOWS_S, scan_beta  # noqa: E402
from pegbudget.data import KNOWN, caches_present, load_archive  # noqa: E402
from pegbudget.feasibility import (  # noqa: E402
    TAU_LTI_WALL,
    TAU_STAR,
    critical_tau,
    floating_case_check,
    tau_star_analytic,
)
from pegbudget.figures import generate_all  # noqa: E402
from pegbudget.oracles import Report  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="skip the numerical sweeps")
    args = parser.parse_args()

    started = time.monotonic()

    print("=" * 78)
    print("Delay budget for stablecoin peg control")
    print("=" * 78)
    print()
    print(f"analytic critical delay, PD and hence PID : tau* = {tau_star_analytic():.0f}")
    print(f"controller-independent LTI wall           : tau  = {TAU_LTI_WALL:.0f}")
    print()
    print("A PID controller can stabilise the panic regime if and only if")
    print("    |beta| * total_loop_delay < 1")
    print("and no LTI controller of any structure can once that product reaches 2.")
    print()

    if args.quick:
        print("[--quick] skipping numerical confirmation and figures")
    else:
        print("confirming the analytic wall numerically ...")
        numeric = critical_tau()
        print(f"  bisection on the stabilising set   : tau* = {numeric:.3f}")
        assert abs(numeric - TAU_STAR) < 0.05, "numerical and analytic walls disagree"

        print("  cross-check from the floating (first-order) formulation:")
        for tau, feasible in floating_case_check().items():
            print(f"    tau = {tau:.1f} -> stabilising gain exists: {feasible}")
        print()

    print("-" * 78)
    print(Report().render())
    print("-" * 78)
    print()
    _print_beta()

    if not args.quick:
        print()
        print("generating figures ...")
        for path in generate_all():
            print(f"  {path.relative_to(ROOT)}")

    print()
    print(f"done in {time.monotonic() - started:.1f}s")
    return 0


def _print_beta() -> None:
    if not caches_present():
        print("no cached klines; skip |beta|. run: python -m pegbudget.data")
        return
    print("|beta| from cached 1-minute klines (fastest window that passes the guards):")
    print("horizon travels with the number; these are not a single constant.")
    print()
    seen: set[str] = set()
    for archive in KNOWN:
        if archive.symbol in seen:
            continue
        seen.add(archive.symbol)
        months = [a for a in KNOWN if a.symbol == archive.symbol]
        times = []
        price = []
        for month in months:
            klines = load_archive(month)
            times.append(klines.times_s)
            price.append(klines.close)
        t = np.concatenate(times)
        p = np.concatenate(price)
        print(f"  {archive.symbol}")
        for window_s, got in scan_beta(t, p, windows_s=WINDOWS_S).items():
            minutes = int(window_s // 60)
            if got is None:
                print(f"    {minutes:>3} min  (no window passed the guards)")
                continue
            print(
                f"    {minutes:>3} min  |beta| = {got.beta:.2e} /s   "
                f"e-fold {got.efold_s / 60:.0f} min   R^2 = {got.r2:.2f}"
            )
    print()
    print("window length travels with the number. the two UST pairs are the cross-check.")


if __name__ == "__main__":
    raise SystemExit(main())
