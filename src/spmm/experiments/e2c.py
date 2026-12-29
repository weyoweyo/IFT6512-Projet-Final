"""E2c: risk aversion and the value of recourse (spec 15 E2c).

Ten validation backtests of the two-stage model, lambda in the grid, with recourse and
static (vbar := 0 in (14)). SP is the run with lambda = 0 and recourse; SP-CVaR takes
the lambda > 0 with the best admissible score among the runs with recourse.
"""

from __future__ import annotations

import json

import pandas as pd

from spmm.backtest import BacktestResult
from spmm.experiments.common import Context, pmap, update_selected, validation_run
from spmm.methods import B1, SP
from spmm.metrics import measures, select


def _one(ctx: Context, item) -> dict:
    lam, recourse = item
    name = f"lam{lam:g}_{'recourse' if recourse else 'static'}"
    path = ctx.out(f"e2c/{name}")
    res = validation_run(
        ctx,
        SP(lam=lam, recourse=recourse, name="SP" if recourse else "SP-static"),
        label=f"e2c-{name}",
        save_to=path,
    )
    return {"lam": lam, "recourse": recourse, "run": name} | measures(res, ctx.market, ctx.signals)


def b1_reference(ctx: Context) -> dict:
    """B1's validation run (from E0 if present) for the admissibility rule."""
    path = ctx.out("e0/b1")
    if (path / "meta.json").exists():
        res = BacktestResult.load(path)
        if (res.params.get("max_weeks") is None) != ctx.quick:
            return measures(res, ctx.market, ctx.signals)
    res = validation_run(ctx, B1(), label="b1-reference", save_to=path)
    return measures(res, ctx.market, ctx.signals)


def run(ctx: Context) -> dict:
    out = ctx.out("e2c")
    lams = list(ctx.cfg.risk.lambda_grid)
    if ctx.quick:
        lams = [lams[0], float(ctx.cfg.risk.lambda_default)]
    items = [(float(l), rc) for l in lams for rc in (True, False)]
    table = pd.DataFrame(pmap(_one, items, ctx))
    b1m = b1_reference(ctx)
    table.to_csv(out / "summary.csv", index=False)
    cand = (
        table[(table.recourse) & (table.lam > 0)].rename(columns={"sd_excess": "sd"}).reset_index(drop=True)
    )
    i, ok = select(
        cand,
        b1m["sd_excess"],
        float(ctx.cfg.selection.admissible_vol_share),
        float(ctx.cfg.selection.tie),
        conservative="lam",
    )
    lam = float(cand.loc[i, "lam"])
    choice = {"lam": lam, "admissible_found": ok, "b1_sd_excess": b1m["sd_excess"], "quick": ctx.quick}
    (out / "choice.json").write_text(json.dumps(choice, indent=1, default=float))
    if not ctx.quick:
        update_selected(lam=lam)
    return {"table": table, "choice": choice}
