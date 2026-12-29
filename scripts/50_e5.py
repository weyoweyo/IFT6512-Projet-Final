"""E5 (optional): robustness of B1 and SP-CVaR with frozen settings; never used for selection.

Usage:  uv run python scripts/50_e5.py [--quick]
It was never run and the report does not use it. It runs on the validation years only: the option
--with-test, which would have opened the test period a second time, is closed.
"""

from spmm.cli import context, parser, show
from spmm.data.calendar import VALIDATION
from spmm.experiments import e4

if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument("--with-test", action="store_true", help="closed: the test period was run once")
    args = p.parse_args()
    if args.with_test:
        raise SystemExit("--with-test is closed: the test period was run once, with the frozen settings.")
    ctx = context(args)
    show(
        e4.run_e5(ctx, (VALIDATION,))[
            ["variant", "method", "period", "S", "sharpe", "volatility", "turnover"]
        ]
    )
