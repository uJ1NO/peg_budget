# pegbudget

How fast does a stablecoin price feed have to be for the controller to survive a run?

If the market starts amplifying the gap instead of closing it, write `beta` for that
feedback and `delay` for the whole loop (oracle + noticing + acting). Then:

- a PID can still work iff `|beta| * delay < 1`
- no linear controller of any shape can once that product hits 2

`1/|beta|` is how fast the gap e-folds when nothing fights it.

On UST in May 2022, the fastest 30-minute stretch that is actually a run
e-folds in about 18 minutes. Two quote assets agree. That is the PID budget:
about 18 minutes of total loop delay. Counting a TWAP as its full window, ten
minutes fits and thirty does not. Longer windows give a slower `|beta|` — the
horizon is part of the number.

![Operating plane](figures/operating_plane.png)

The derivation is in [`docs/result.md`](docs/result.md). One command rebuilds every
number and figure:

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/reproduce.py
```

`--quick` skips the slow sweeps. `pytest -m "not slow"` is the fast test subset.

Loop delays for Sky and Aave are in [`docs/protocols.md`](docs/protocols.md).
crvUSD is in that note too, without a single delay to quote. Those protocols
are not floating-peg PIDs. The numbers are delays, not verdicts.

MIT.
