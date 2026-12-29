"""Multistage experiments (spec 15): E3a algorithms, E3c tree quality, E3b value of stages.

E3a: extensive form, progressive hedging (three fixed and three adaptive penalties) and
SDDP on 512-path trees, plus larger trees. The farmer test runs first.
E3c: 20 trees per date, extensive form: spread of the optimal value and the root decision.
E3b: a weekly simulation at sleeve level for each horizon H and CVaR weight lambda_ms;
both are chosen by the score (D21: at the fixed lambda_ms = 0.05 of spec 13 the root
decision was all cash on every tree tried, so lambda_ms is selected with H). Run E3b
before E3a and E3c so that they use the selected values.
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from spmm.data.calendar import VALIDATION
from spmm.experiments.common import Context, pmap, update_selected
from spmm.metrics import interval, score, select
from spmm.models import farmer
from spmm.models import multistage as ms
from spmm.models import tree as tr
from spmm.models.ph import AdaptiveParams, ProgressiveHedging, initial_penalty
from spmm.models.sddp import SDDP
from spmm.seeds import rng


def tree_at(
    ctx: Context,
    j: int,
    H: int,
    tree_no: int = 1,
    per_regime: int | None = None,
    w_prev: np.ndarray | None = None,
    lam_ms: float | None = None,
) -> tuple[tr.ScenarioTree, ms.SleeveData]:
    eng = ctx.engine()
    s, m, cfg, st = ctx.signals, ctx.market, ctx.cfg, ctx.settings
    t = int(s.pos[j])
    hist = ms.history_for(s, eng.regimes, j, eng.j0)
    R0 = float((1 + m.panel.rf[t]) ** 5 - 1)
    T = tr.build_tree(
        hist,
        int(eng.regimes[j]),
        s.mu(j, st.theta),
        R0,
        H,
        m.date(t).date(),
        tree_no,
        per_regime,
        int(cfg.multistage.max_redraws),
        int(cfg.seeds.base),
    )
    d = ms.SleeveData(
        gamma=s.gamma[j],
        kappa=s.kappa[j],
        w_prev=np.r_[1.0, np.zeros(5)] if w_prev is None else w_prev,
        lam=st.lam_ms if lam_ms is None else lam_ms,
        beta=st.beta,
        L=float(cfg.limits.leverage),
        W0=float(cfg.multistage.w0),
    )
    return T, d


# ----------------------------------------------------------------------------- E3a
def farmer_check(cfg) -> dict:
    v, x = farmer.solve_extensive()
    ph = ProgressiveHedging(
        farmer.scenario_problems(), tol=float(cfg.ph.tolerance), max_iter=int(cfg.ph.max_iter)
    )
    fixed = ph.run(ph.reference_penalty(float(cfg.ph.zeta_ref)), False, v_star=v)
    adapt = ph.run(
        ph.reference_penalty(float(cfg.ph.zeta_ref)),
        True,
        v_star=v,
        params=AdaptiveParams.from_config(cfg.ph),
    )
    sd = SDDP(farmer.FarmerMarkov(), 3, rng("farmer", "sddp")).run(max_iter=100, stop_gap=1e-6)
    out = {
        "EF": v,
        "plan": x.tolist(),
        "WS": farmer.wait_and_see(),
        "EEV": farmer.expected_value_solution(),
        "PH_fixed": (fixed.status, fixed.objective),
        "PH_adaptive": (adapt.status, adapt.objective),
        "SDDP": (sd.lower, sd.upper),
    }
    if not (fixed.status == adapt.status == "Converged" and abs(sd.upper - v) < 1e-3 * abs(v)):
        raise AssertionError(f"farmer test failed: {out}")
    return out


def _e3a_tree(ctx: Context, item) -> dict:
    day, per_regime, quick = item
    cfg = ctx.cfg
    j = ctx.j_of(day)
    T, d = tree_at(ctx, j, 3, 1, per_regime)
    ef = ms.solve_extensive(T, d)
    rows, hist = [], {}
    base = {
        "date": day,
        "per_regime": per_regime or 4,
        "paths": T.n_paths,
        "nodes": T.n_nodes,
        "v_star": ef.obj,
    }
    rows.append(
        base | {"method": "EF", "iterations": 1, "time": ef.time, "value": ef.obj, "status": "Optimal"}
    )
    max_iter = 60 if quick else int(cfg.ph.max_iter)
    ph = ProgressiveHedging(
        ms.path_problems(T, d),
        tol=float(cfg.ph.tolerance),
        max_iter=max_iter,
        wrong_rel=float(cfg.ph.wrong_rel),
        wrong_floor=1.0,
    )
    start = ph.initial()
    prm = AdaptiveParams.from_config(cfg.ph)
    ref = initial_penalty(start[2], start[3], float(cfg.ph.zeta_ref))
    runs = []
    if per_regime is None:
        runs += [(f"PH fixed {mult:g}x", mult * ref, False) for mult in cfg.ph.fixed_multipliers]
        runs += [
            (f"PH adaptive zeta={z:g}", initial_penalty(start[2], start[3], float(z)), True)
            for z in cfg.ph.zeta_grid
        ]
    else:
        runs.append((f"PH adaptive zeta={float(cfg.ph.zeta_ref):g}", ref, True))
    if quick:
        runs = runs[:1] + runs[-1:] if len(runs) > 1 else runs
    for name, rho0, adaptive in runs:
        r = ph.run(rho0, adaptive, v_star=ef.obj, params=prm, start=start)
        rows.append(
            base
            | {
                "method": name,
                "iterations": r.iterations,
                "time": r.time,
                "value": r.objective,
                "status": r.status,
                "rho0": r.rho0,
                "root_cash": ms.root_from_keys(r.xhat, d)[0],
            }
        )
        hist[name] = r.history.assign(method=name)
    sd = SDDP(ms.SleeveMarkov(T, d), int(cfg.sddp.paths_per_iter), rng(day, "sddp", per_regime or 4))
    r = sd.run(
        max_iter=30 if quick else int(cfg.sddp.max_iter),
        stop_gap=float(cfg.sddp.stop_gap_bp),
        ub_every=int(cfg.sddp.ub_every),
    )
    rows.append(
        base
        | {
            "method": "SDDP",
            "iterations": r.iterations,
            "time": r.time,
            "value": r.upper,
            "lower": r.lower,
            "status": "Converged" if r.converged else "Limit",
            "stat_stop_iter": r.stat_stop_iter,
        }
    )
    hist["SDDP"] = r.history.assign(method="SDDP")
    for row in rows:
        row["gap_bp"] = row["value"] - ef.obj
        row["gap_pct"] = 100 * row["gap_bp"] / max(1.0, abs(ef.obj))
    histories = pd.concat(hist.values(), ignore_index=True).assign(date=day, per_regime=per_regime or 4)
    return {"rows": rows, "history": histories}


def run_e3a(ctx: Context) -> dict:
    out = ctx.out("e3a")
    cfg = ctx.cfg
    check = farmer_check(cfg)
    (out / "farmer.json").write_text(json.dumps(check, indent=1, default=float))
    items = [(d, None, ctx.quick) for d in cfg.experiments.e3a_dates]
    if not ctx.quick:
        items += [
            (d, int(n), False)
            for d in cfg.experiments.e3a_large_dates
            for n in cfg.experiments.e3a_large_per_regime
        ]
    else:
        items = items[:1]
    res = pmap(_e3a_tree, items, ctx)
    table = pd.DataFrame([row for r in res for row in r["rows"]])
    hist = pd.concat([r["history"] for r in res], ignore_index=True)
    table.to_csv(out / "summary.csv", index=False)
    hist.to_parquet(out / "history.parquet")
    return {"table": table, "history": hist, "farmer": check}


# ----------------------------------------------------------------------------- E3c
def _e3c(ctx: Context, item) -> list[dict]:
    day, n_trees = item
    j = ctx.j_of(day)
    lam_ms = float(ctx.cfg.experiments.e3c_lam_ms)  # I21: not the selected value
    rows = []
    for k in range(1, n_trees + 1):
        T, d = tree_at(ctx, j, 3, k, lam_ms=lam_ms)
        ef = ms.solve_extensive(T, d)
        w, Lt = ms.root_mapping(ef.a, d.gamma, d.L, float(ctx.cfg.multistage.min_leverage_cap))
        rows.append(
            {
                "date": day,
                "tree": k,
                "lam_ms": lam_ms,
                "value": ef.obj,
                "cash": ef.w_root[0],
                "L_t": Lt,
                "held": "".join(str(i) for i in np.flatnonzero(ef.a > 1e-6)),
                "redraws": T.meta["redraws"],
                **{f"a{i}": v for i, v in enumerate(ef.a)},
            }
        )
    return rows


def run_e3c(ctx: Context) -> dict:
    out = ctx.out("e3c")
    dates = list(ctx.cfg.experiments.e3c_dates)
    n = int(ctx.cfg.experiments.e3c_trees)
    if ctx.quick:
        dates, n = dates[:2], 5
    raw = pd.DataFrame([r for rows in pmap(_e3c, [(d, n) for d in dates], ctx) for r in rows])
    raw.to_csv(out / "raw.csv", index=False)
    summ = []
    for day, g in raw.groupby("date", sort=False):
        m, sd, hw = interval(g.value.to_numpy())
        mode = g.held.mode().iloc[0]
        row = {
            "date": day,
            "lam_ms": float(g.lam_ms.iloc[0]),
            "value_mean": m,
            "value_sd": sd,
            "value_halfwidth": hw,
            "L_t_mean": g.L_t.mean(),
            "L_t_sd": g.L_t.std(ddof=1),
            "same_set_share": float((g.held == mode).mean()),
            "modal_set": mode,
        }
        for i in range(5):
            row[f"a{i}_mean"], row[f"a{i}_sd"] = g[f"a{i}"].mean(), g[f"a{i}"].std(ddof=1)
        summ.append(row)
    summary = pd.DataFrame(summ)
    summary.to_csv(out / "summary.csv", index=False)
    return {"raw": raw, "summary": summary}


# ----------------------------------------------------------------------------- E3b
def _e3b(ctx: Context, item) -> dict:
    H, lam_ms, max_weeks = item
    s = ctx.signals
    weeks = ctx.market.cal.weeks(VALIDATION)
    if max_weeks:
        weeks = weeks[:max_weeks]
    w_prev = np.r_[1.0, np.zeros(5)]
    rows = []
    for j in weeks:
        T, d = tree_at(ctx, int(j), H, 1, None, w_prev, lam_ms)
        t0 = time.perf_counter()
        ef = ms.solve_extensive(T, d)
        elapsed = time.perf_counter() - t0
        rex, r0 = np.nan_to_num(s.Rex[j]), float(s.rf_week[j])
        growth = float(ef.w_root @ np.r_[1 + r0, 1 + rex + r0])
        rows.append(
            {
                "H": H,
                "lam_ms": lam_ms,
                "j": int(j),
                "date": s.dates[j],
                "excess": growth - 1 - r0,
                "transfer": float(np.abs(ef.w_root[1:] - w_prev[1:]).sum()),
                "time": elapsed,
                "cash": ef.w_root[0],
                "equal_mix": float(rex.mean()),
            }
        )
        w_prev = ms.drift(ef.w_root, rex, r0)
    return {"H": H, "lam_ms": lam_ms, "rows": rows}


def run_e3b(ctx: Context) -> dict:
    out = ctx.out("e3b")
    grid = list(ctx.cfg.multistage.horizon_grid)
    lams = list(ctx.cfg.multistage.lambda_ms_grid)
    max_weeks = 26 if ctx.quick else None
    if ctx.quick:
        grid, lams = [grid[0], int(ctx.cfg.multistage.horizon)], [lams[1], lams[-1]]
    items = [(int(H), float(lam), max_weeks) for H in grid for lam in lams]
    res = pmap(_e3b, items, ctx)
    raw = pd.DataFrame([r for x in res for r in x["rows"]])
    raw.to_csv(out / "raw.csv", index=False)
    first = raw[(raw.H == grid[0]) & (raw.lam_ms == lams[0])]
    ref = first.equal_mix.to_numpy()
    rows = []
    for (H, lam), g in raw.groupby(["H", "lam_ms"]):
        e = g.excess.to_numpy()
        S, m, C = score(e)
        rows.append(
            {
                "H": H,
                "lam_ms": lam,
                "mean_excess": m,
                "volatility": float(np.sqrt(52) * e.std(ddof=1)),
                "cvar95": C,
                "S": S,
                "sd": float(e.std(ddof=1)),
                "transfer_mean": g.transfer.mean(),
                "time_mean": g.time.mean(),
                "cash_share": float((g.cash > 1 - 1e-6).mean()),
            }
        )
    table = pd.DataFrame(rows)
    # ties: the smaller H, then the larger lambda_ms
    table = table.sort_values(["H", "lam_ms"], ascending=[True, False]).reset_index(drop=True)
    table["order"] = np.arange(len(table))
    i, ok = select(
        table,
        float(ref.std(ddof=1)),
        float(ctx.cfg.selection.admissible_vol_share),
        float(ctx.cfg.selection.tie),
        conservative="order",
        ascending_conservative=True,
    )
    table.to_csv(out / "summary.csv", index=False)
    choice = {
        "H": int(table.loc[i, "H"]),
        "lam_ms": float(table.loc[i, "lam_ms"]),
        "admissible_found": ok,
        "equal_mix_sd": float(ref.std(ddof=1)),
        "quick": ctx.quick,
    }
    (out / "choice.json").write_text(json.dumps(choice, indent=1, default=float))
    if not ctx.quick:
        update_selected(H=choice["H"], lam_ms=choice["lam_ms"])
    return {"raw": raw, "table": table, "choice": choice}
