"""E2c: risk aversion lambda, with recourse and static, ten validation backtests.
Table 7 and Figure 2 of the report.

Usage:  uv run python scripts/13_e2c.py [--quick] [--processes 4]
Writes results/e2c/ and selects lambda for SP-CVaR.
"""

from spmm.cli import context, parser, show
from spmm.experiments import e2c

if __name__ == "__main__":
    ctx = context(parser(__doc__).parse_args())
    out = e2c.run(ctx)
    show(
        out["table"][
            [
                "lam",
                "recourse",
                "S",
                "sharpe",
                "net_annual_return",
                "volatility",
                "cvar95",
                "turnover",
                "empty_share",
                "breach_freq",
                "forced_weeks",
            ]
        ]
    )
    show(out["choice"])
