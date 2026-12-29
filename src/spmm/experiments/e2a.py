"""E2a: sample size of the two-stage model (spec 12 §8, spec 15 E2a).

On each of the 24 dates, from cash, lambda = 0.05: v* on the whole pool P_t; for each N
and replication a sample (plain and mean-matched), its optimum, solve time and the
value G = F~(x_N) of its book on P_t. Because P_t is finite, v* is exact; at lambda > 0
F~ >= F, so the gaps are upper bounds (audit note). N is the smallest size whose mean
gap (mean-matched) is below 0.5 bp and whose mean time is below 10 s.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from spmm.experiments.common import Context, pmap, the_24_dates, update_selected
from spmm.metrics import interval
from spmm.models import twostage
from spmm.scenarios import sample
from spmm.seeds import rng


def _date(ctx: Context, item) -> list[dict]:
    j, kind, n_grid, reps = item
    cfg = ctx.cfg
    lam = float(cfg.saa.lambda_study)
    wk = ctx.engine().week(j, float(cfg.fund.nav), np.zeros(30))
    inp = wk.inputs()
    pool = wk.pool(inp.alpha)
    ref = twostage.solve(inp, pool, lam, ipm_min=int(cfg.solver.ipm_min_scenarios))
    rows = []
    day = str(wk.date.date())
    for scheme in ("plain", "mean-matched"):
        for N in n_grid:
            for r in range(1, reps + 1):
                g = rng(day, "e2a", scheme, N, r, base=int(cfg.seeds.base))
                sc = sample(pool, int(N), g, inp.alpha, mean_matched=scheme == "mean-matched")
                sol = twostage.solve(inp, sc, lam, ipm_min=int(cfg.solver.ipm_min_scenarios))
                G = twostage.evaluate(inp, pool, sol.x, lam)
                rows.append(
                    {
                        "date": day,
                        "kind": kind,
                        "scheme": scheme,
                        "N": int(N),
                        "rep": r,
                        "v_hat_bp": 1e4 * sol.obj,
                        "G_bp": 1e4 * G,
                        "v_star_bp": 1e4 * ref.obj,
                        "gap_bp": 1e4 * (G - ref.obj),
                        "time": sol.time,
                        "ref_time": ref.time,
                        "pool": len(pool),
                        "ess": pool.ess,
                    }
                )
    return rows


def summarise(raw: pd.DataFrame) -> pd.DataFrame:
    out = []
    for (scheme, N), g in raw.groupby(["scheme", "N"]):
        per_date = g.groupby("date")
        m, sd, hw = interval(g.v_hat_bp.to_numpy())
        out.append(
            {
                "scheme": scheme,
                "N": N,
                "v_hat_mean_bp": m,
                "v_hat_halfwidth_bp": hw,
                "bias_bp": float((per_date.v_star_bp.first() - per_date.v_hat_bp.mean()).mean()),
                "gap_mean_bp": float(g.gap_bp.mean()),
                "gap_max_bp": float(g.gap_bp.max()),
                "time_mean": float(g.time.mean()),
            }
        )
    return pd.DataFrame(out)


def choose_n(summary: pd.DataFrame, gap_bp: float, time_s: float) -> tuple[int, str]:
    mm = summary[summary.scheme == "mean-matched"].sort_values("N")
    ok = mm[(mm.gap_mean_bp < gap_bp) & (mm.time_mean < time_s)]
    if not ok.empty:
        return int(ok.N.iloc[0]), "rule"
    fast = mm[mm.time_mean < time_s]
    if not fast.empty:  # fallback: the most accurate size that is fast enough
        return int(fast.loc[fast.gap_mean_bp.idxmin(), "N"]), "fallback: no N met the gap rule"
    return int(mm.N.iloc[0]), "fallback: no N met the time rule"


def run(ctx: Context) -> dict:
    cfg = ctx.cfg
    out = ctx.out("e2a")
    dates = the_24_dates(ctx.market, cfg)
    n_grid = list(cfg.saa.n_grid)
    reps = int(cfg.saa.replications)
    if ctx.quick:
        dates, n_grid, reps = dates.iloc[[0, 12]], n_grid[:2], 3
    items = [(int(r.j), r.kind, n_grid, reps) for r in dates.itertuples()]
    raw = pd.DataFrame([row for rows in pmap(_date, items, ctx) for row in rows])
    raw.to_csv(out / "raw.csv", index=False)
    summary = summarise(raw)
    summary.to_csv(out / "summary.csv", index=False)
    N, how = choose_n(summary, float(cfg.saa.gap_bp), float(cfg.saa.time_s))
    choice = {"N": N, "how": how, "quick": ctx.quick}
    (out / "choice.json").write_text(json.dumps(choice, indent=1))
    if not ctx.quick:
        update_selected(n=N)
    return {"raw": raw, "summary": summary, "choice": choice}
