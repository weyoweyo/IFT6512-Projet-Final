"""E5 (optional): robustness of B1 and SP-CVaR with frozen settings; never used for selection.

Usage:  uv run python scripts/50_e5.py [--quick] [--with-test]
It was never run and the report does not use it. --with-test would open the test period again:
do not use it with the submitted results.
"""

from spmm.cli import context, parser, show
from spmm.data.calendar import TEST, VALIDATION
from spmm.experiments import e4

if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument("--with-test", action="store_true")
    args = p.parse_args()
    ctx = context(args)
    periods = (VALIDATION, TEST) if args.with_test else (VALIDATION,)
    show(e4.run_e5(ctx, periods)[["variant", "method", "period", "S", "sharpe", "volatility", "turnover"]])
