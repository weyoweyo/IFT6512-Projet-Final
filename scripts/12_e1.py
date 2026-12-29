"""E1: chance constraint, Forms A and B, on the 24 dates (spec 11 §7).
Table 4 of the report.

Usage:  uv run python scripts/12_e1.py [--quick] [--processes 4]
Writes results/e1/ and selects the backtest form and the admissible eps.
"""

from spmm.cli import context, parser, show
from spmm.experiments import e1

if __name__ == "__main__":
    ctx = context(parser(__doc__).parse_args())
    out = e1.run(ctx)
    show(out["summary"])
    show(out["choice"])
