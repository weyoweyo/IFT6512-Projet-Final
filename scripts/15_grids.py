"""B3 (lambda_mv) and CC (admissible eps) validation grids, selected by the score.
Section 5.1 of the report (the chosen values).

Usage:  uv run python scripts/15_grids.py [--quick] [--processes 4]
Writes results/grids/ and selects lambda_mv and eps. Run after E0 (b, tau and the reference run of B1) and
E1 (form and admissible eps).
"""

from spmm.cli import context, parser, show
from spmm.experiments import grids

if __name__ == "__main__":
    ctx = context(parser(__doc__).parse_args())
    out = grids.run(ctx)
    show(out["b3"][["lam_mv", "S", "sharpe", "volatility", "turnover"]])
    show(out["cc"][["eps", "S", "sharpe", "volatility", "cc_breach_rate"]])
    show(out["choice"])
