"""E0: choice of the kernel bandwidth b and half-life tau (spec 09 §7, spec 15 E0, D18).

For each validation week j and each pair (b, tau): q_j = psi-weighted 5% quantile of the
B1 book's return over the pool, pi_j = realized return of that book; tick loss
mean (pi - q)(0.05 - 1{pi < q}). The pair with the lowest loss is chosen (plain
minimum: the one-standard-error rule of spec 09 would favour b = tau = inf, which has
the largest ESS by construction; spec 15 rejects that rule for the same reason).
Also the QLIKE table of phi (spec 02 §5, burn-in years; phi stays 0.94).
"""

from __future__ import annotations

import itertools
import json

import numpy as np
import pandas as pd

from spmm.data.calendar import VALIDATION
from spmm.experiments.common import Context, update_selected, validation_run
from spmm.methods import B1
from spmm.metrics import tick_loss
from spmm.risk import qlike_table
from spmm.scenarios import weighted_quantile
from spmm.universe import TICKERS


def run(ctx: Context) -> dict:
    out = ctx.out("e0")
    cfg, cal, s = ctx.cfg, ctx.market.cal, ctx.signals
    res = validation_run(ctx, B1(), label="e0-b1", save_to=ctx.out("e0/b1"))
    eng = ctx.engine()
    level = float(cfg.scenarios.var_level)
    pairs = list(itertools.product(cfg.scenarios.b_grid, cfg.scenarios.tau_grid))
    weeks = [j for j in cal.weeks(VALIDATION) if j in set(res.weekly.j)]
    book = dict(zip(res.weekly.j, res.books["target"], strict=True))
    pi, Q, ESS = [], {p: [] for p in pairs}, {p: [] for p in pairs}
    for j in weeks:
        x = book[j]
        raw = eng.raw_pool(j)
        u = raw.week @ x
        ax = float(s.alpha(j, ctx.settings.theta) @ x)
        pi.append(float(np.nan_to_num(s.Rw[j]) @ x))
        for b, tau in pairs:
            psi = raw.weights(float(b), float(tau))
            y = u - psi @ u + ax
            Q[(b, tau)].append(weighted_quantile(y, psi, level))
            ESS[(b, tau)].append(1.0 / np.sum(psi**2))
    pi = np.array(pi)
    rows = []
    for b, tau in pairs:
        tl = tick_loss(pi, np.array(Q[(b, tau)]), level)
        rows.append(
            {
                "b": float(b),
                "tau": float(tau),
                "loss": tl.loss,
                "se": tl.se,
                "hit_rate": tl.hit_rate,
                "median_ess": float(np.median(ESS[(b, tau)])),
                "weeks": len(pi),
            }
        )
    table = pd.DataFrame(rows)
    best = table.loc[table.loss.idxmin()]
    table["chosen"] = (table.b == best.b) & (table.tau == best.tau)
    table.to_csv(out / "tickloss.csv", index=False)
    q = qlike_table(ctx.market.panel.r, ctx.market.panel.dates, cfg, TICKERS)
    q.to_csv(out / "qlike.csv")
    choice = {"b": float(best.b), "tau": float(best.tau), "loss": float(best.loss), "quick": ctx.quick}
    (out / "choice.json").write_text(json.dumps(choice, indent=1))
    if not ctx.quick:
        update_selected(b=choice["b"], tau=choice["tau"])
    return {"table": table, "qlike": q, "choice": choice}
