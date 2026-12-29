"""B3 and CC grids (spec 15): validation backtests selected by the score."""

from __future__ import annotations

import json

import pandas as pd

from spmm.experiments.common import Context, pmap, read_selected, update_selected, validation_run
from spmm.experiments.e2c import b1_reference
from spmm.methods import B3, CC
from spmm.metrics import measures, select


def _b3(ctx: Context, lam_mv: float) -> dict:
    res = validation_run(
        ctx,
        B3(),
        ctx.settings.with_(lam_mv=lam_mv),
        label=f"grid-b3-{lam_mv:g}",
        save_to=ctx.out(f"grids/b3_{lam_mv:g}"),
    )
    return {"lam_mv": lam_mv} | measures(res, ctx.market, ctx.signals)


def _cc(ctx: Context, eps: float) -> dict:
    res = validation_run(
        ctx, CC(), ctx.settings.with_(eps=eps), label=f"grid-cc-{eps:g}", save_to=ctx.out(f"grids/cc_{eps:g}")
    )
    return {"eps": eps} | measures(res, ctx.market, ctx.signals)


def run(ctx: Context) -> dict:
    out = ctx.out("grids")
    cfg = ctx.cfg
    sel = read_selected().get("settings", {})
    b1m = b1_reference(ctx)
    share, tie = float(cfg.selection.admissible_vol_share), float(cfg.selection.tie)
    lam_grid = list(cfg.risk.lambda_mv_grid)
    eps_grid = sel.get("admissible_eps", list(cfg.risk.epsilon_grid))
    if ctx.quick:
        lam_grid, eps_grid = lam_grid[1:3], eps_grid[:1]
    b3 = pd.DataFrame(pmap(_b3, [float(x) for x in lam_grid], ctx)).rename(columns={"sd_excess": "sd"})
    cc = pd.DataFrame(pmap(_cc, [float(x) for x in eps_grid], ctx)).rename(columns={"sd_excess": "sd"})
    b3.to_csv(out / "b3.csv", index=False)
    cc.to_csv(out / "cc.csv", index=False)
    i, ok_b3 = select(b3, b1m["sd_excess"], share, tie, conservative="lam_mv")
    k, ok_cc = select(cc, b1m["sd_excess"], share, tie, conservative="eps", ascending_conservative=True)
    choice = {
        "lam_mv": float(b3.loc[i, "lam_mv"]),
        "eps": float(cc.loc[k, "eps"]),
        "admissible_found": {"B3": ok_b3, "CC": ok_cc},
        "quick": ctx.quick,
    }
    (out / "choice.json").write_text(json.dumps(choice, indent=1, default=float))
    if not ctx.quick:
        update_selected(lam_mv=choice["lam_mv"], eps=choice["eps"])
    return {"b3": b3, "cc": cc, "choice": choice}
