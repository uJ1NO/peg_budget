"""How fast must a stablecoin's price feed be for its controller to survive a run?

The answer is a single dimensionless number. Writing `beta` for the local market
feedback gain and `delay` for the total control-loop delay, a PD controller, and hence
any PID controller, can stabilise the panic regime (`beta < 0`) if and only if

    |beta| * delay < 1

and no LTI controller of any structure can do so once `|beta| * delay >= 2`.

See `docs/result.md` for the statement and derivation, and `pegbudget.core` for the
model this rests on.
"""

from __future__ import annotations

from pegbudget.core import TAU_LTI_WALL, char_poly, crossing_curve, rhp_root_count
from pegbudget.feasibility import (
    TAU_STAR,
    critical_tau,
    floating_case_check,
    region_area,
    region_is_nonempty,
    stable_points,
    tau_star_analytic,
)
from pegbudget.oracles import Feed, Report, RunScenario, Verdict, tau_of, verdict

__version__ = "0.1.0"

__all__ = [
    "TAU_LTI_WALL",
    "TAU_STAR",
    "Feed",
    "Report",
    "RunScenario",
    "Verdict",
    "char_poly",
    "critical_tau",
    "crossing_curve",
    "floating_case_check",
    "region_area",
    "region_is_nonempty",
    "rhp_root_count",
    "stable_points",
    "tau_of",
    "tau_star_analytic",
    "verdict",
]
