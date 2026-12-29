"""E1: the chance constraint (spec 11 §7, spec 15 E1).

On each of the 24 dates, from cash: one mean-matched sample of N = 250; for each eps
Form A (MILP, started from Form B) and Form B (CVaR LP), and once the LP without the
constraint. Out-of-sample breach probability on the whole pool P_t.

The backtest uses Form A if the median time of all Form A solves is below 20 s, Form B
otherwise; eps is admissible if the mean out-of-sample breach of that form is at most
2 eps (D20). If no eps is admissible the smallest is kept, and the report says so.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from spmm.experiments.common import Context, pmap, the_24_dates, update_selected
from spmm.models import chance
from spmm.scenarios import sample
from spmm.seeds import rng


def _date(ctx: Context, item) -> list[dict]:
    j, kind, time_limit = item
    cfg = ctx.cfg
    wk = ctx.engine().week(j, float(cfg.fund.nav), np.zeros(30))
    inp = wk.inputs()
    pool = wk.pool(inp.alpha)
    day = str(wk.date.date())
    sc = sample(pool, int(cfg.saa.n_chance), rng(day, "e1", 0, base=int(cfg.seeds.base)), inp.alpha, True)
    plain = chance.solve_plain(inp, sc)
    rows = [
        {
            "date": day,
            "kind": kind,
            "eps": np.nan,
            "form": "plain",
            "obj_bp": 1e4 * plain.obj,
            "time": plain.time,
            "status": plain.status,
            "gap": 0.0,
            "given_up": 0,
            "in_sample": plain.in_sample_breach,
            "out_of_sample": chance.breach_probability(plain.x, inp, pool),
            "gross": float(np.abs(plain.x).sum()),
            "binding": ",".join(map(str, plain.binding)),
        }
    ]
    for eps in cfg.risk.epsilon_grid:
        fb = chance.solve_form_b(inp, sc, float(eps))
        fa = chance.solve_form_a(
            inp, sc, float(eps), time_limit=time_limit, mip_gap=float(cfg.solver.mip_gap), warm=fb
        )
        for sol in (fa, fb):
            rows.append(
                {
                    "date": day,
                    "kind": kind,
                    "eps": float(eps),
                    "form": sol.form,
                    "obj_bp": 1e4 * sol.obj,
                    "time": sol.time,
                    "status": sol.status,
                    "gap": sol.gap,
                    "given_up": sol.given_up,
                    "in_sample": sol.in_sample_breach,
                    "out_of_sample": chance.breach_probability(sol.x, inp, pool),
                    "gross": float(np.abs(sol.x).sum()),
                    "binding": ",".join(map(str, sol.binding)),
                }
            )
    for r in rows:
        r["cost_of_constraint_bp"] = r["obj_bp"] - rows[0]["obj_bp"]
    return rows


def run(ctx: Context) -> dict:
    cfg = ctx.cfg
    out = ctx.out("e1")
    dates = the_24_dates(ctx.market, cfg)
    time_limit = float(cfg.solver.mip_time_experiment)
    if ctx.quick:
        dates, time_limit = dates.iloc[[0, 12]], 20.0
    items = [(int(r.j), r.kind, time_limit) for r in dates.itertuples()]
    raw = pd.DataFrame([row for rows in pmap(_date, items, ctx) for row in rows])
    a = raw[raw.form == "A"].set_index(["date", "eps"])
    b = raw[raw.form == "B"].set_index(["date", "eps"])
    convex_cost = (b.obj_bp - a.obj_bp.reindex(b.index)).rename("cost_of_convex_form_bp").reset_index()
    raw = raw.merge(convex_cost, on=["date", "eps"], how="left")
    raw.to_csv(out / "raw.csv", index=False)
    form = (
        "A"
        if float(raw[raw.form == "A"].time.median()) < float(cfg.solver.mip_backtest_max_median_s)
        else "B"
    )
    used = raw[raw.form.str.startswith(form)]
    summary = (
        raw[raw.form != "plain"]
        .groupby(["form", "eps", "kind"])
        .agg(
            out_of_sample=("out_of_sample", "mean"),
            in_sample=("in_sample", "mean"),
            obj_bp=("obj_bp", "mean"),
            cost_bp=("cost_of_constraint_bp", "mean"),
            time_median=("time", "median"),
            timed_out=("status", lambda s: int((s == "time_limit").sum())),
            mip_gap=("gap", "max"),
        )
        .reset_index()
    )
    summary.to_csv(out / "summary.csv", index=False)
    factor = float(cfg.selection.epsilon_factor)
    oos = used.groupby("eps").out_of_sample.mean()
    admissible = [float(e) for e, v in oos.items() if v <= factor * e]
    note = ""
    if not admissible:
        admissible = [float(min(cfg.risk.epsilon_grid))]
        note = "no eps met the 2-eps rule; the smallest eps is kept"
    choice = {
        "cc_form": form,
        "admissible_eps": admissible,
        "mean_oos_breach": oos.to_dict(),
        "note": note,
        "quick": ctx.quick,
    }
    (out / "choice.json").write_text(json.dumps(choice, indent=1, default=float))
    if not ctx.quick:
        update_selected(cc_form=form, admissible_eps=admissible)
    return {"raw": raw, "summary": summary, "choice": choice}
