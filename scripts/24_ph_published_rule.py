"""Progressive hedging with the adaptive penalty rule exactly as published (Zehtabian and Bastin, 2016).

The package (``src/spmm/models/ph.py``, frozen with the code version of the test run) differs from
the paper in two tests of the adaptive rule:

1. Step 1 asks whether the penalty term is large next to the Lagrangian. The paper compares it with
   the mean over the paths of |f_s + pi_s'(X_s - Xhat_s)|; the package takes the mean without the
   absolute value. In Model 3 this mean is negative as long as the plan expects a gain, so the test
   always holds and Steps 2 and 3 of the rule are never reached.
2. At the first iteration the package skips Step 2; the paper compares the disagreement of the
   paths with that of the starting plans.

This script runs the adaptive rule with the paper's two tests on the four 512-path trees of E3a,
with the CVaR term (the selected lambda_ms) and without it, from the three starting penalties. The
runs of the package are in results/e3a/ and results/e3a_lambda0/. It was added at the last check, it
uses validation dates only and it selects nothing. Its result is two sentences of Section 5.6 of
the report.

``run_adaptive(..., published=False)`` is the loop of the package again; a test checks that it gives
the same iterations as ``ProgressiveHedging.run``.

Usage:  uv run python scripts/24_ph_published_rule.py [--quick] [--processes 4]
Writes results/e3a_published_rule/summary.csv (about 5 minutes with 4 processes). Run after E3b.
"""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
import scipy.sparse as sp

from spmm.cli import context, parser, show
from spmm.experiments.common import Context, pmap
from spmm.experiments.e3 import tree_at
from spmm.models import multistage as ms
from spmm.models.ph import (
    CONVERGED,
    INFEASIBLE,
    LIMIT,
    WRONG,
    AdaptiveParams,
    ProgressiveHedging,
    adaptive_update,
    initial_penalty,
)
from spmm.models.solve import SolverError


def run_adaptive(
    ph: ProgressiveHedging,
    start: tuple[np.ndarray, np.ndarray, float, float],
    rho0: float,
    v_star: float,
    prm: AdaptiveParams,
    published: bool = True,
) -> dict:
    """The loop of ``ProgressiveHedging.run`` with the adaptive rule.

    ``published=True`` uses the two tests of the paper (see the head of this file);
    ``published=False`` uses those of the package.
    """
    t0 = time.perf_counter()
    X, xhat, _, sq0 = start
    path_of = ph.scen_of_col[ph.na]  # the path of each non-anticipative entry
    order = np.sort(ph.na)
    pi, rho = np.zeros(len(ph.na)), float(rho0)
    dD_prev = sq0 if published else None  # the disagreement of the starting plans
    rows, status, k = [], None, 0
    for k in range(1, ph.max_iter + 1):
        q = ph.joint.c.copy()
        q[ph.na] += pi - rho * xhat
        try:
            if k == 1:
                P = sp.csc_matrix((np.full(len(order), rho), (order, order)), shape=(ph.n, ph.n))
                X = ph.qp.solve(P, q).x
            else:
                X = ph.qp.resolve(np.full(len(order), rho), q).x
        except SolverError:
            status = INFEASIBLE
            break
        xna = X[ph.na]
        xhat_new = ph.average(X)
        dP = ph.esq(xhat_new - xhat)
        dD = ph.esq(xna - xhat_new)
        sq_old, sq_new = ph.esq(xhat), ph.esq(xhat_new)
        crit = np.sqrt(ph.esq(xna - xhat) / max(1.0, sq_old))
        fs = ph.f(X)
        obj = float(ph.p @ fs)
        if published:  # the Lagrangian of each path, then the mean of its absolute value
            lagrangian = fs + np.bincount(path_of, weights=pi * (xna - xhat), minlength=len(fs))
            lagr = float(ph.p @ np.abs(lagrangian))
        else:
            lagr = obj + float(ph.p_e @ (pi * (xna - xhat)))
        pi = pi + rho * (xna - xhat_new)
        rows.append({"iter": k, "rho": rho, "dP": dP, "dD": dD, "crit": crit, "objective": obj})
        xhat = xhat_new
        if crit <= ph.tol:
            status = CONVERGED
            break
        rho = adaptive_update(rho, dP, dD, dD_prev, sq_new, sq_old, lagr, prm)
        dD_prev = dD
    obj = float(ph.p @ ph.f(X))
    if status is None:
        na_viol = np.sqrt(ph.esq(X[ph.na] - xhat) / max(1.0, ph.esq(xhat)))
        status = LIMIT if na_viol <= ph.na_floor else INFEASIBLE
    gap = obj - v_star
    if status == CONVERGED and abs(gap) > ph.wrong_rel * max(ph.wrong_floor, abs(v_star)):
        status = WRONG
    history = pd.DataFrame(rows)
    return {
        "status": status,
        "iterations": k,
        "time": time.perf_counter() - t0,
        "value": obj,
        "gap_bp": gap,
        "rho0": float(rho0),
        "growth": float(history.rho.max() / history.rho.iloc[0]) if len(history) else float("nan"),
        "history": history,
    }


def _tree(ctx: Context, item: tuple[str, float, bool]) -> list[dict]:
    """One tree of E3a (same date, same draw) at one CVaR weight, from every starting penalty."""
    day, lam_ms, quick = item
    cfg = ctx.cfg
    T, d = tree_at(ctx, ctx.j_of(day), 3, 1, None, lam_ms=lam_ms)
    v_star = ms.solve_extensive(T, d).obj
    ph = ProgressiveHedging(
        ms.path_problems(T, d),
        tol=float(cfg.ph.tolerance),
        max_iter=60 if quick else int(cfg.ph.max_iter),
        wrong_rel=float(cfg.ph.wrong_rel),
        wrong_floor=1.0,
    )
    start = ph.initial()
    prm = AdaptiveParams.from_config(cfg.ph)
    rows = []
    for zeta in list(cfg.ph.zeta_grid)[: 1 if quick else None]:
        r = run_adaptive(ph, start, initial_penalty(start[2], start[3], float(zeta)), v_star, prm)
        del r["history"]
        base = {"date": day, "lam_ms": lam_ms, "paths": T.n_paths, "v_star": v_star}
        rows.append(base | {"method": f"PH adaptive zeta={float(zeta):g}"} | r)
    return rows


def run(ctx: Context) -> pd.DataFrame:
    dates = list(ctx.cfg.experiments.e3a_dates)[: 1 if ctx.quick else None]
    weights = dict.fromkeys((float(ctx.settings.lam_ms), 0.0))  # with the CVaR term, and without it
    items = [(day, lam_ms, ctx.quick) for lam_ms in weights for day in dates]
    table = pd.DataFrame([row for rows in pmap(_tree, items, ctx) for row in rows])
    table.to_csv(ctx.out("e3a_published_rule") / "summary.csv", index=False)
    return table


if __name__ == "__main__":
    t = run(context(parser(__doc__).parse_args()))
    show(t[["date", "lam_ms", "method", "iterations", "time", "gap_bp", "status", "growth"]])
