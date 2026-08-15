<!--
  DRAFT. Rewrite this in your own words before making the repository public.
  If you cannot explain a sentence here without help, do not publish that sentence.
  Also replace <YOUR NAME> in LICENSE.
-->

# pegbudget

**How fast does a stablecoin's price feed have to be for its controller to survive a run?**

There is an exact answer, and it is a single number.

A floating-peg stablecoin such as RAI sets its redemption rate with a feedback
controller. That controller assumes the market pulls the price back towards the
redemption price. In a run, momentum selling can dominate arbitrage and that feedback
flips sign, so the loop that used to correct deviations starts amplifying them.

Write `beta` for the local market feedback gain and `delay` for the **total** control
loop delay — oracle staleness, plus time to recognise the regime, plus actuation. Then:

> A PD controller on the redemption rate, and therefore any PID controller, can
> stabilise the panic regime **if and only if `|beta| * delay < 1`**.
>
> No LTI controller of any structure can stabilise it once `|beta| * delay >= 2`.

Because both bounds constrain one dimensionless product, checking a configuration means
computing one number rather than sweeping parameters.

## What that means in seconds

`1/|beta|` is the e-folding time of the run: how fast the gap between market and
redemption price grows when nothing opposes it.

| how fast the run diverges | max total loop delay, PID | max for any LTI controller |
|---|---|---|
| 1 hour | 3600 s | 7200 s |
| 10 minutes | 600 s | 1200 s |
| 2 minutes | 120 s | 240 s |

![Operating plane](figures/operating_plane.png)

The green region is where a PID controller can work at all. The consequence worth
noticing is that the budget is a **sum**: a 30-second regime detector spends a quarter
of the entire budget in a two-minute run, before the oracle has contributed anything.

A second consequence is a design tension. Long TWAP windows and delayed-price modules
are chosen deliberately, to make oracles expensive to manipulate. This result says that
same choice can put peg defence mathematically out of reach in a fast run.

## Reproduce it

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/reproduce.py
```

That prints every number and regenerates every figure from scratch, in a few minutes.
`--quick` skips the numerical sweeps.

```bash
.venv/bin/python -m pytest              # everything
.venv/bin/python -m pytest -m "not slow"  # fast subset, a couple of seconds
```

## How it is checked

The bound is derived in closed form in [`docs/result.md`](docs/result.md). The tests pin
it from several independent directions: the root counter is an argument-principle
winding number on the exact quasi-polynomial rather than a Padé approximation of the
delay, and it is verified against the delay-free Routh–Hurwitz answer; the stability
boundary is verified to place roots on the imaginary axis; bisection recovers the
analytic wall numerically; and a structurally different formulation of the same system,
first-order instead of second-order, produces the same bound from different algebra.

## What this is not

- A frozen-time linearisation with constant `beta`. It rules configurations out; it does
  not certify that any configuration is safe.
- The wall at 2 binds **LTI** controllers. Time-varying and predictive controllers are
  not covered, and are the known escape route.
- **`|beta|` is not estimated here.** The bound is exact but parameterised by a quantity
  that has to come from data. Until that is done, the numbers above are illustrations of
  the method, not findings about any named protocol.

If you think any of this is wrong, the derivation is in `docs/result.md` and the code is
a few hundred lines. Please open an issue and say where.

## Licence

MIT.
