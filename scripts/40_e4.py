"""E4: the seven methods with the selected settings; Table 8, Figure 5.

Usage:  uv run python scripts/40_e4.py [--quick] [--processes 4]            validation only
        uv run python scripts/40_e4.py --unlock-test                         the single test run
The test run needs a frozen results/selected.json (scripts/30_select.py), the same code
version, and the full validation runs of this script; it refuses to run a second time.
"""

from spmm.cli import context, parser, show
from spmm.experiments import e4

if __name__ == "__main__":
    p = parser(__doc__)
    p.add_argument(
        "--unlock-test", action="store_true", help="run the test period (once, after 30_select.py)"
    )
    p.add_argument("--skip-validation", action="store_true", help="reuse the saved validation runs")
    args = p.parse_args()
    ctx = context(args)
    if not args.skip_validation:
        show(
            e4.run_validation(ctx)[
                [
                    "method",
                    "S",
                    "sharpe",
                    "net_annual_return",
                    "volatility",
                    "max_drawdown",
                    "turnover",
                    "breach_freq",
                ]
            ]
        )
    if args.unlock_test:
        if args.quick:
            raise SystemExit("the test run is never a quick run")
        show(
            e4.run_test(unlock=True)[
                ["method", "S", "sharpe", "net_annual_return", "volatility", "max_drawdown"]
            ]
        )
