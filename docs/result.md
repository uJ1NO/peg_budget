# A delay budget for stablecoin peg control

## Statement

Let `beta` be the local feedback gain of the market on the peg: the rate at which the
market price is pulled towards the redemption price. In calm conditions arbitrage makes
this restoring, `beta > 0`. In a run, momentum selling can dominate arbitrage and the
local gain flips sign, `beta < 0`, so the loop that used to correct deviations amplifies
them instead.

Let `delay` be the **total** control-loop delay: oracle staleness, plus the time to
recognise the regime, plus actuation latency.

> **A PD controller on the redemption rate, and therefore any PID controller, can
> stabilise the panic regime if and only if**
> ```
> |beta| * delay < 1
> ```
> **and no LTI controller of any structure can stabilise it once `|beta| * delay >= 2`.**

Both bounds are on a single dimensionless product, so there is one number to check per
configuration rather than a parameter sweep. Write it `tau = |beta| * delay`.

## Model

The market's log price `p_m` relaxes towards the redemption price `P_r` at rate `beta`,
and the controller sets the redemption *rate*, so the redemption price integrates the
control action. Working in log price also cancels the equilibrium price factor. With
`beta = -b`, `b > 0` in the panic regime, and PD action on measurements delayed by
`delay`:

```
d p_m / dt     = -beta (p_m - log P_r)      =>  (s - b) E = -b V
d log P_r / dt = r = -(K_p + K_d s) e^{-s*delay} E
```

Eliminating gives the characteristic quasi-polynomial

```
s^2 - b s - b (K_d s + K_p) e^{-s*delay} = 0
```

Substituting `sigma = s / b` collapses all four parameters into one:

```
sigma^2 - sigma - (k_d sigma + k_p) e^{-sigma tau} = 0
tau = b * delay = |beta| * delay,   k_d = K_d,   k_p = K_p / |beta|
```

The plant has an unstable pole at `sigma = 1` and a pole at the origin from the
integrating actuator.

## Derivation of `tau* = 1`

At zero delay the quasi-polynomial reduces to a quadratic,
`sigma^2 - (1 + k_d) sigma - k_p`, so Routh-Hurwitz gives the stabilising quadrant

```
k_d < -1   and   k_p < 0
```

whose corner is `(k_p, k_d) = (0, -1)`. Note both gains are negative: in the panic
regime the stabilising action is to let the redemption price move *towards* the market,
not to defend harder. The stabilising set stays anchored at this corner as delay grows.

Substituting `sigma = j nu` into the quasi-polynomial and separating real and imaginary
parts gives a 2x2 linear system in the gains with determinant `nu`, so the stability
boundary is closed form and needs no root finding:

```
k_p(nu) = -nu^2 cos(nu tau) + nu sin(nu tau)
k_d(nu) = -cos(nu tau)      - nu sin(nu tau)
```

Expanding about `nu = 0`:

```
k_p(nu) = nu^2 (tau - 1) + nu^4 (tau^2/2 - tau^3/6) + O(nu^6)
k_d(nu) = -1 + nu^2 tau (tau/2 - 1)                 + O(nu^4)
```

Stability still requires `k_p < 0`: otherwise `Delta(0) = -k_p <= 0` while
`Delta(sigma) -> +infinity` along the positive real axis, forcing a real root in the
right half plane.

The leading term of `k_p` changes sign at `tau = 1`. For `tau < 1` the boundary curve
leaves the corner into `k_p < 0` and encloses a set of stabilising gains. For `tau >= 1`
it leaves into `k_p > 0` and nothing remains. At exactly `tau = 1` the quadratic term
vanishes and the quartic term `nu^4 / 3 > 0` confirms the set has already closed.

Hence `tau* = 1`.

## Why this covers all of PID, and the wall at 2

Two results from the delay-margin literature do the extending:

- **Ma & Chen** (IEEE TAC 2018; IEEE TAC 2021) show that for second-order systems the
  PID delay margin *coincides* with the PD delay margin, that proportional action
  contributes nothing to delay margin, and that integral action strictly reduces it.
  So PD is the optimistic bound for the whole PID family, and `tau* = 1` is an upper
  bound for any PID tuning.
- **Middleton & Miller** (IEEE TAC 2007) bound the delay margin achievable by *any* LTI
  controller for a plant with a single real unstable pole `p` by `2/p`, tight in this
  case. Here `p = |beta|`, giving the wall at `tau = 2`.

The first of these has a direct practical consequence: the common instinct of raising
the proportional gain when a run is detected targets precisely the gain that provably
buys no delay robustness at all, and adding integral action makes the margin worse.

## Verification

`tests/` pins the result from several independent directions:

1. The right-half-plane root counter, an argument-principle winding number on the exact
   quasi-polynomial rather than a Pade approximation of the delay, reproduces the
   delay-free Routh-Hurwitz answer including the root counts of the unstable cases. It
   is also invariant to contour radius and discretisation.
2. Points on the closed-form crossing curve are verified to place a root on the
   imaginary axis to within `1e-9`.
3. The series expansion underpinning the derivation is checked numerically, including
   the sign flip at `tau = 1` and the quartic behaviour exactly at the wall.
4. Bisection on the stabilising set recovers `tau* = 1` to about one part in a thousand,
   with the residual coming from probe resolution as the set collapses. The set's area
   falls by more than ten orders of magnitude across `tau` in `[0, 1]`, and the area
   measured exactly at `tau = 1` is around `1e-10`, numerically indistinguishable from
   the analytic answer of zero.
5. **A structurally different model gives the same wall.** Tracking the protocol's own
   redemption price instead of a fixed dollar anchor produces *first-order* error
   dynamics, `sigma - 1 - k_p e^{-sigma tau} = 0`, whose imaginary-axis crossings
   require `tan(nu tau) = nu`. A positive solution exists only for `tau < 1`. Same
   bound, entirely different algebra.

## Scope and limitations

Stated plainly, because the result is easy to over-read.

- This is a **frozen-time linearisation** with constant `beta`. Real `beta` varies, so
  this is necessary-condition reasoning: it rules configurations out, it does not
  certify that a configuration is safe.
- The bound at 2 applies to **LTI** controllers. Time-varying control can achieve an
  arbitrarily large delay margin (Miller & Davison), and model-predictive control is not
  LTI. The honest claims are about the PID family, and separately about the LTI class.
- Saturation, discretisation, noise, and the collateral channel are all absent from the
  model.
- `|beta|` is estimated from 1-minute Binance klines by the fastest log-linear
  expansion of the peg gap that stays above 20 bps, grows over the window, and
  fits with R^2 at least 0.8. On UST, May 2022, two quote assets (BUSD and
  USDT) agree to two figures:

  | window | `|beta|` | e-fold |
  |---|---|---|
  | 30 min | 9.2–9.3e-4 /s | ~18 min |
  | 60 min | 3.0–3.1e-4 /s | ~54–56 min |
  | 120 min | 2.0e-4 /s | ~85 min |

  The window dependence is real. Do not quote `|beta|` without the horizon. At
  the 30-minute rate the PID budget is about 18 minutes of total loop delay.
  Counting a TWAP as its full window, 10 minutes is inside `tau* = 1` and 30
  minutes is not. Historical runs were slow enough that the wall is real but
  not universally fatal.

  USDC, March 2023, is slower and is **not** a finding: one quote asset, and
  USDT itself was rich that week. Quotes are USDT/BUSD, never USD. DAI is not
  on Binance.

  Named-protocol loop delays are in `docs/protocols.md`. They are delays
  read from the contracts and the docs those protocols publish, not a
  verdict that any protocol is safe.

## References

- D. Ma and J. Chen, "Delay margin of low-order systems achievable by PID controllers,"
  IEEE Trans. Automatic Control, 2018.
- D. Ma, J. Chen et al., "Delay robustness of PID control of second-order systems:
  pseudoconcavity, exact delay margin, and performance tradeoff," IEEE Trans. Automatic
  Control, 2021.
- R. H. Middleton and D. E. Miller, "On the achievable delay margin using LTI control
  for unstable plants," IEEE Trans. Automatic Control, 2007.
- D. E. Miller and D. E. Davison, "Stabilization in the presence of an uncertain
  arbitrarily large delay," IEEE Trans. Automatic Control, 2005.
- A. Klages-Mundt and A. Minca, "(In)stability for the blockchain: deleveraging spirals
  and stablecoin attacks," arXiv:1906.02152.
- BlockScience, "Summoning the money god: applying control theory to RAI."
- "Improving DeFi mechanisms with dynamic games and optimal control: a case study in
  stablecoins," arXiv:2410.21446.
