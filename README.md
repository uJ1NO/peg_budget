# pegbudget

How fast does a stablecoin price feed have to be for the controller to survive a run?

If the market starts amplifying the gap instead of closing it, write `beta` for that
feedback and `delay` for the whole loop (oracle + noticing + acting). Then:

- a PID can still work iff `|beta| * delay < 1`
- no linear controller of any shape can once that product hits 2

`1/|beta|` is how fast the gap e-folds when nothing fights it. A two-minute run
leaves 120 seconds of total budget. A 30-second detector already spends a quarter
of that.

![Operating plane](figures/operating_plane.png)

The derivation is in [`docs/result.md`](docs/result.md). One command rebuilds every
number and figure:

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/reproduce.py
```

`--quick` skips the slow sweeps. `pytest -m "not slow"` is the fast test subset.

I am estimating `|beta|` from historical depegs so this can be pointed at live
protocols instead of made-up run speeds. Until those estimates are pinned, the
second table in `reproduce.py` is a method, not a finding.

MIT.
