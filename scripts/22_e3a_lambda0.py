"""E3a again with lambda_ms = 0: does the comparison of the algorithms depend on an easy answer?

On the trees of Table 8 (lambda_ms = 0.05) the best plan is to hold cash. This script repeats the
512-path part of E3a on the same dates, with the same trees and penalties, but without the CVaR
term, so that the best plan can take risk. It was added at the final review, it uses validation
dates only and it selects nothing. Its result is one paragraph of Section 5.6 of the report.

Usage:  uv run python scripts/22_e3a_lambda0.py [--quick] [--processes 4]
Writes results/e3a_lambda0/summary.csv (about 15 minutes with 4 processes).
"""

from __future__ import annotations

from dataclasses import replace

import pandas as pd

from spmm.cli import context, parser, show
from spmm.experiments import e3
from spmm.experiments.common import Context, pmap
from spmm.models.multistage import solve_extensive


def run(ctx: Context) -> pd.DataFrame:
    ctx = replace(ctx, settings=ctx.settings.with_(lam_ms=0.0))  # the only change
    dates = list(ctx.cfg.experiments.e3a_dates)[: 1 if ctx.quick else None]
    results = pmap(e3._e3a_tree, [(day, None, ctx.quick) for day in dates], ctx)
    table = pd.DataFrame([row for r in results for row in r["rows"]])
    for day in dates:  # share of wealth in cash at the root of the best plan
        root = solve_extensive(*e3.tree_at(ctx, ctx.j_of(day), 3)).w_root
        table.loc[(table.date == day) & (table.method == "EF"), "root_cash"] = root[0]
    table.to_csv(ctx.out("e3a_lambda0") / "summary.csv", index=False)
    return table


if __name__ == "__main__":
    t = run(context(parser(__doc__).parse_args()))
    show(t[["date", "paths", "method", "iterations", "time", "value", "gap_bp", "status", "root_cash"]])
