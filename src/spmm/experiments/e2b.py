"""E2b (VSS and EVPI along the SP run) and E2d (VSS against fund size), spec 15.

E2b: at each validation decision, the x0 and the weekly sample of the SP run of E2c:
RP, EEV, WS, VSS, EVPI at lambda = 0; VSS_lambda = F_lambda(x_MV) - RP_lambda at the
selected lambda (exact F); out-of-sample VSS = F(x_MV; P_t) - F(x_SP; P_t).

E2d: on the 24 dates from cash with NAV $100M, $1bn and $5bn.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from spmm.backtest import BacktestResult
from spmm.experiments.common import Context, pmap, the_24_dates
from spmm.models import twostage


def _week(ctx: Context, item) -> dict:
    j, nav, x0 = item
    st = ctx.settings
    wk = ctx.engine().week(j, nav, np.asarray(x0))
    inp = wk.inputs()
    scen = wk.sample(inp.alpha, st.n)
    voi = twostage.value_of_information(inp, scen)
    lam = st.lam
    rp_l = twostage.solve(inp, scen, lam, st.beta).obj
    fl_mv = twostage.evaluate(inp, scen, voi.x_mv, lam, st.beta, exact=True)
    pool = wk.pool(inp.alpha)
    oos = twostage.evaluate(inp, pool, voi.x_mv, 0.0) - twostage.evaluate(inp, pool, voi.x_sp, 0.0)
    return {
        "j": j,
        "date": wk.date,
        "regime": int(ctx.engine().regimes[j]),
        "RP_bp": 1e4 * voi.RP,
        "EEV_bp": 1e4 * voi.EEV,
        "WS_bp": 1e4 * voi.WS,
        "VSS_bp": 1e4 * voi.VSS,
        "EVPI_bp": 1e4 * voi.EVPI,
        "VSS_lam_bp": 1e4 * (fl_mv - rp_l),
        "VSS_oos_bp": 1e4 * oos,
        "lam": lam,
    }


def run_e2b(ctx: Context) -> dict:
    out = ctx.out("e2b")
    sp = BacktestResult.load(ctx.out("e2c/lam0_recourse"))
    w = sp.weekly
    items = [
        (int(j), float(nav), sp.books["x0"][i].tolist())
        for i, (j, nav) in enumerate(zip(w.j, w.nav_t, strict=True))
    ]
    if ctx.quick:
        items = items[:8]
    raw = pd.DataFrame(pmap(_week, items, ctx))
    raw.to_csv(out / "raw.csv", index=False)
    rows = []
    for name, g in [("all", raw), ("calm", raw[raw.regime == 0]), ("stress", raw[raw.regime == 1])]:
        for q in ("VSS_bp", "EVPI_bp", "VSS_lam_bp", "VSS_oos_bp"):
            v = g[q].to_numpy()
            if len(v):
                rows.append(
                    {
                        "subset": name,
                        "quantity": q,
                        "mean": v.mean(),
                        "median": np.median(v),
                        "q05": np.quantile(v, 0.05),
                        "q95": np.quantile(v, 0.95),
                        "share_above_0.01bp": float(np.mean(v > 0.01)),
                        "weeks": len(v),
                    }
                )
    summary = pd.DataFrame(rows)
    summary.to_csv(out / "summary.csv", index=False)
    ordered = bool(((raw.WS_bp <= raw.RP_bp + 1e-3) & (raw.RP_bp <= raw.EEV_bp + 1e-3)).all())
    return {"raw": raw, "summary": summary, "ordered": ordered}


def _date_nav(ctx: Context, item) -> dict:
    j, kind, nav = item
    wk = ctx.engine().week(j, nav, np.zeros(30))
    inp = wk.inputs()
    scen = wk.sample(inp.alpha, ctx.settings.n)
    voi = twostage.value_of_information(inp, scen)
    rp = twostage.solve(inp, scen, 0.0)
    return {
        "date": wk.date,
        "kind": kind,
        "nav": nav,
        "RP_bp": 1e4 * voi.RP,
        "EEV_bp": 1e4 * voi.EEV,
        "WS_bp": 1e4 * voi.WS,
        "VSS_bp": 1e4 * voi.VSS,
        "EVPI_bp": 1e4 * voi.EVPI,
        "forced_share": rp.forced_share,
        "gross": float(np.abs(rp.x).sum()),
    }


def run_e2d(ctx: Context) -> dict:
    out = ctx.out("e2d")
    dates = the_24_dates(ctx.market, ctx.cfg)
    if ctx.quick:
        dates = dates.iloc[[0, 12]]
    items = [
        (int(r.j), r.kind, float(nav)) for r in dates.itertuples() for nav in ctx.cfg.experiments.e2d_navs
    ]
    raw = pd.DataFrame(pmap(_date_nav, items, ctx))
    raw.to_csv(out / "raw.csv", index=False)
    summary = raw.groupby(["nav", "kind"])[
        ["RP_bp", "EEV_bp", "WS_bp", "VSS_bp", "EVPI_bp", "forced_share"]
    ].mean()
    summary.to_csv(out / "summary.csv")
    return {"raw": raw, "summary": summary.reset_index()}
