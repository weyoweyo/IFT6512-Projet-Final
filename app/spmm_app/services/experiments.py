"""The experiments of the report, as tidy tables and as the few facts that its conclusions quote.

Every experiment uses validation weeks only. Values in bp are basis points of the NAV of the fund.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..ports import Results
from . import results as saved

BP = 1e4
KINDS = ("calm dates", "stress dates")


def day(date) -> str:
    return f"{pd.Timestamp(date):%Y-%m-%d}"


# ------------------------------------------------------------------------------ chance constraint
FORMS = {"A": "Form A, exact (MILP)", "B": "Form B, CVaR (LP)"}


def chance_rows(results: Results) -> pd.DataFrame:
    """Breach probability of the book on all scenarios of its date: one dot per date."""
    d = results.table("exp_chance").dropna(subset=["eps"])
    return pd.DataFrame(
        {
            "row": [f"{f}, ε = {e:.0%}" for f, e in zip(d.form, d.eps, strict=True)],
            "series": np.where(d.kind == "calm", *KINDS),
            "each": [day(x) for x in d.date],
            "value": d.out_of_sample,
        }
    )


def chance_targets(results: Results) -> pd.DataFrame:
    d = results.table("exp_chance").dropna(subset=["eps"])
    d = d.sort_values(["form", "eps"]).drop_duplicates(["form", "eps"])
    row = [f"{f}, ε = {e:.0%}" for f, e in zip(d.form, d.eps, strict=True)]
    return pd.DataFrame({"row": row, "value": d.eps})


def chance_frontier(results: Results) -> pd.DataFrame:
    """Mean over the 24 dates: how likely a breach stays, and what the constraint costs."""
    d = results.table("exp_chance").dropna(subset=["eps"])
    g = d.groupby(["form", "eps"], as_index=False)[["out_of_sample", "cost_of_constraint_bp"]].mean()
    said = [f"{e:.0%}" for e in g.eps]
    return pd.DataFrame(
        {
            "series": g.form.map(FORMS),
            "setting": said,
            "x": g.out_of_sample,
            "value": g.cost_of_constraint_bp,
            "name": [f"ε = {s}" for s in said],
            "step": g.groupby("form").cumcount(),
        }
    )


def chance_facts(results: Results) -> dict:
    d = results.table("exp_chance")
    plain, held = d[d.form == "plain"], d[d.eps.notna()]
    above = (held.out_of_sample > held.eps).groupby([held.form, held.eps]).sum()
    s = results.table("exp_chance_summary")
    return {
        "dates": d.date.nunique(),
        "plain": plain.groupby("kind").out_of_sample.mean().to_dict(),
        "dates_above": {f: [int(above[f, e]) for e in sorted(held.eps.unique())] for f in ("A", "B")},
        "largest_mean_cost_bp": float(s.cost_bp.max()),
        "seconds": {
            f: (float(g.time_median.min()), float(g.time_median.max())) for f, g in s.groupby("form")
        },
        "scenarios": results.facts("methods")["methods"]["CC"]["n_chance"],
    }


# ------------------------------------------------------------------------------ sample size
PLAIN_SEES, PLAIN_COSTS, MATCHED = (
    "plain sample: what the model reports",
    "plain sample: what its book costs",
    "mean-matched sample: both",
)


def sample_size(results: Results) -> pd.DataFrame:
    s = results.table("exp_sample_size_summary")
    plain, matched = s[s.scheme == "plain"], s[s.scheme == "mean-matched"]
    parts = [
        pd.DataFrame({"N": plain.N, "series": PLAIN_SEES, "value": plain.v_hat_mean_bp}),
        pd.DataFrame({"N": plain.N, "series": PLAIN_COSTS, "value": plain.gap_mean_bp}),
        pd.DataFrame({"N": matched.N, "series": MATCHED, "value": matched.gap_mean_bp}),
    ]
    out = pd.concat(parts, ignore_index=True)
    return out.assign(value=out.value.where(out.value.abs() > 1e-9, 0.0))  # rounding noise of the solver


def sample_time(results: Results) -> pd.DataFrame:
    s = results.table("exp_sample_size_summary")
    names = {"plain": "plain sample", "mean-matched": "mean-matched sample"}
    return pd.DataFrame({"N": s.N, "series": s.scheme.map(names), "value": s.time_mean})


def sample_facts(results: Results) -> dict:
    s = results.table("exp_sample_size_summary").set_index(["scheme", "N"])
    sizes = sorted({n for _, n in s.index})
    return {
        "sizes": sizes,
        "reports": {n: float(s.v_hat_mean_bp["plain", n]) for n in sizes},
        "costs": {n: float(s.gap_mean_bp["plain", n]) for n in sizes},
        "largest_matched_gap": float(s.gap_max_bp["mean-matched"].abs().max()),
        "seconds": {n: float(s.time_mean["mean-matched", n]) for n in sizes},
        "chosen": results.facts("methods")["methods"]["SP"]["n"],
    }


# ------------------------------------------------------------------------------ value of scenarios
def value_over_time(results: Results) -> pd.DataFrame:
    v = results.table("exp_value")
    names = {"VSS_lam_bp": "with the CVaR term (λ = 0.05)", "VSS_bp": "average gain only (λ = 0)"}
    out = v[["date", *names]].rename(columns=names).melt("date", var_name="series", value_name="value")
    return out.assign(date=pd.to_datetime(out.date))


def information_over_time(results: Results) -> pd.DataFrame:
    v = results.table("exp_value")
    return pd.DataFrame({"date": pd.to_datetime(v.date), "series": "EVPI", "value": v.EVPI_bp})


def forced_by_size(results: Results) -> pd.DataFrame:
    s = results.table("exp_value_size_summary")
    series = np.where(s.kind == "calm", *KINDS)
    return pd.DataFrame({"size": s.nav / 1e9, "series": series, "value": s.forced_share})


def value_by_size(results: Results) -> pd.DataFrame:
    s = results.table("exp_value_size_summary")
    return pd.DataFrame(
        {
            "fund": [f"${n / 1e9:g} billion" if n >= 1e9 else f"${n / 1e6:g} million" for n in s.nav],
            "dates": s.kind,
            "vss": s.VSS_bp.where(s.VSS_bp.abs() > 1e-9, 0.0),
            "evpi": s.EVPI_bp,
            "forced": s.forced_share,
        }
    )


def value_facts(results: Results) -> dict:
    v = results.table("exp_value")
    tol = 1e-6  # bp: tolerance of the solver
    ordered = (v.WS_bp <= v.RP_bp + tol) & (v.RP_bp <= v.EEV_bp + tol)
    w = saved.weekly(results, "validation", ["B2", "SP"]).pivot(index="date", columns="method", values="ret")
    return {
        "weeks": len(v),
        "vss_median": float(v.VSS_bp.median()),
        "vss_share_above": float((v.VSS_bp > 0.01).mean()),
        "vss_lam_mean": float(v.VSS_lam_bp.mean()),
        "vss_lam_range": tuple(float(q) for q in v.VSS_lam_bp.quantile([0.05, 0.95])),
        "evpi_mean": float(v.EVPI_bp.mean()),
        "ordered_weeks": int(ordered.sum()),
        "correlation": float(w.corr().iloc[0, 1]),
    }


# ------------------------------------------------------------------------------ risk aversion
RECOURSE = {"with": "with planned forced trades", "without": "static, no forced trade"}


def _by_aversion(results: Results) -> pd.DataFrame:
    """The ten backtests: five values of λ, with recourse first and then without."""
    r = results.table("runs")
    r = r[r.family == "lambda"].sort_values(["recourse", "lam"])
    return r.assign(series=r.recourse.map(RECOURSE)).reset_index(drop=True)


def risk_and_return(results: Results) -> pd.DataFrame:
    r = _by_aversion(results)
    frame = pd.DataFrame(
        {
            "series": r.series,
            "setting": [f"{v:g}" for v in r.lam],
            "x": r.cvar95,
            "value": r.net_annual_return,
            "step": r.groupby("series").cumcount(),
        }
    )
    # the empty books (λ = 0.1 and 0.2) lie on one point: one name for all of them, on the last one
    empty = r.always_empty.to_numpy(bool)
    together = "λ = " + ", ".join(dict.fromkeys(frame.setting[empty]))
    last = int(np.flatnonzero(empty)[-1])
    frame["name"] = [
        (together if k == last else "") if empty[k] else f"λ = {s}" for k, s in enumerate(frame.setting)
    ]
    return frame


def aversion_table(results: Results) -> pd.DataFrame:
    r = _by_aversion(results)
    return pd.DataFrame(
        {
            "series": r.series,
            "lam": r.lam,
            "return": r.net_annual_return,
            "volatility": r.volatility,
            "sharpe": r.sharpe.where(~r.always_empty.astype(bool)),  # P14: an empty book has no ratio
            "cvar": r.cvar95,
            "weeks_empty": r.empty_share,
        }
    )


def leverage_by_aversion(results: Results) -> pd.DataFrame:
    v = results.table("variants_weekly")
    v = v[v.run.str.startswith("lambda/") & v.run.str.endswith("/recourse")]
    series = [f"λ = {r.split('/')[1]}" for r in v.run]
    return pd.DataFrame({"date": pd.to_datetime(v.date), "series": series, "value": v.leverage})


def aversion_facts(results: Results) -> dict:
    t = aversion_table(results)
    planned = t[t.series == RECOURSE["with"]].set_index("lam")
    lev = leverage_by_aversion(results)
    chosen = lev[lev.series == "λ = 0.05"].set_index("date").value
    by_year = chosen.groupby(chosen.index.year).mean()
    return {
        "volatility": planned.volatility.to_dict(),
        "always_empty": [lam for lam, e in planned.weeks_empty.items() if e == 1.0],
        "leverage_by_year": by_year.to_dict(),
    }


# ------------------------------------------------------------------------------ number of stages
def stages(results: Results, column: str) -> pd.DataFrame:
    d = results.table("exp_stages")
    value = d[column].where(d[column].abs() > 1e-9, 0.0)
    return pd.DataFrame(
        {"stages": [f"H = {h}" for h in d.H], "λ": [f"λ = {v:g}" for v in d.lam_ms], "value": value}
    )


def stages_table(results: Results) -> pd.DataFrame:
    """Expected and realized gain of Model 3 alone at its setting, for five draws of the trees."""
    d = results.table("exp_draws_sleeves")
    d = d[(d.H == 4) & ~d.net_means]
    return pd.DataFrame(
        {
            "draw": ["used in the study" if k == 0 else f"other draw {k}" for k in d.draw],
            "expected": d.expected_bp,
            "realized": d.excess_bp,
            "costs": d.own_cost_bp,
        }
    ).reset_index(drop=True)


def stages_facts(results: Results) -> dict:
    chosen = results.facts("methods")["methods"]["SP-MS"]
    s = results.table("exp_stages")
    d = results.table("exp_draws_sleeves")
    gross = d[~d.net_means]
    score = gross.pivot(index="draw", columns="H", values="S").drop(index=0)
    outcomes = results.table("exp_draws_outcomes").set_index(["H", "outcomes"]).cash_share
    traded = s[s.cash_share < 1]
    return {
        "H": chosen["H"],
        "lam_ms": chosen["lam_ms"],
        "one_stage_cash": float(s[(s.H == 1) & (s.lam_ms > 0)].cash_share.min()),
        "settings": len(s),
        "never_left_cash": int((s.cash_share == 1).sum()),
        "lost_against_cash": int((traded.mean_excess < 0).sum()),
        "other_draws": len(score),
        "other_draws_where_3_beats_4": int((score[3] > score[4]).sum()),
        "used": stages_table(results).iloc[0].to_dict(),
        "others_realized": tuple(stages_table(results).realized.iloc[1:].agg(["max", "min"])),
        "net_forecasts_cash": float(d[d.net_means].cash_share.iloc[0]),
        "two_stages_cash": {int(n): float(outcomes[2, n]) for n in outcomes[2].index},
    }


# ------------------------------------------------------------------------------ trees
TREES = ("H = 3, λ = 0 (no CVaR term)", "H = 4, λ = 0.05 (setting of SP-MS)")


def tree_rows(results: Results) -> pd.DataFrame:
    """The leverage that the first decision asks for, one dot per random tree."""
    first = results.table("exp_trees").rename(columns={"L_t": "cap"})
    used = results.table("exp_draws_trees")
    kind = results.table("exp_chance").drop_duplicates("date").set_index("date").kind
    parts = [
        pd.DataFrame(
            {
                "row": [f"{day(d)}, {kind[d]}" for d in t.date],
                "series": name,
                "each": t.tree.astype(str),
                "value": t.cap,
            }
        )
        for name, t in zip(TREES, (first, used), strict=True)
    ]
    out = pd.concat(parts, ignore_index=True)
    return out.sort_values("row", key=lambda c: c.str.split(", ").str[::-1].str.join(" "), kind="stable")


def tree_facts(results: Results) -> dict:
    first, used = results.table("exp_trees"), results.table("exp_draws_trees")
    selected = results.table("exp_trees_selected_lambda")
    cash_first = first.cash.sub(1).abs() < 1e-6
    held = first[~cash_first].groupby("date").held
    cash = (used.held == "cash").groupby(used.date).mean()
    return {
        "dates": first.date.nunique(),
        "trees": int(first.groupby("date").size().iloc[0]),
        "cash_at_selected": int((selected.cash.sub(1).abs() < 1e-6).sum()),
        "built_at_selected": len(selected),
        "one_sleeve_dates": int((held.nunique() == 1).sum()),
        "cash_dates": int(cash_first.groupby(first.date).all().sum()),
        "mixed_dates": int(((cash > 0) & (cash < 1)).sum()),
        "largest": float(used.cap.max()),
    }


# ------------------------------------------------------------------------------ algorithms
EF, SDDP = "Extensive form", "SDDP"
RULES = {
    "PH fixed 0.1x": "PH fixed, 0.1×",
    "PH fixed 1x": "PH fixed, 1×",
    "PH fixed 10x": "PH fixed, 10×",
    "PH adaptive zeta=0.01": "PH adaptive, 0.1×",
    "PH adaptive zeta=0.1": "PH adaptive, 1×",
    "PH adaptive zeta=0.5": "PH adaptive, 5×",
}
ALGORITHMS = {"EF": EF, "SDDP": SDDP} | RULES
STATES = {  # how the study names the end of a run -> how the page names it
    "Optimal": "at the optimum",
    "Converged": "at the optimum",
    "Limit": "iteration limit",
    "Infeasible": "paths still disagree",
    "Wrong": "stopped at a wrong point",
}
CHECKS = {
    "As in the report": "exp_algorithms",
    "Without the CVaR term": "exp_algorithms_no_cvar",
    "Adaptive rule as published": "exp_algorithms_published_rule",
}


def tree_names(results: Results) -> list[str]:
    """The four 512-path trees, by date."""
    d = results.table("exp_algorithms")
    return [day(x) for x in d[d.paths == 512].date.unique()]


def runs_of_algorithms(results: Results, check: str) -> pd.DataFrame:
    d = results.table(CHECKS[check])
    if check == "Adaptive rule as published":
        d = d[d.lam_ms > 0]
    d = d[d.paths == 512]
    return pd.DataFrame(
        {
            "row": d.method.map(ALGORITHMS),
            "column": [day(x) for x in d.date],
            "state": d.status.map(STATES),
            "time": d.time,
            "iterations": d.iterations,
            "gap": d.gap_bp.where(d.status != "Infeasible"),  # paths that disagree have no plan to compare
        }
    ).reset_index(drop=True)


def larger_trees(results: Results) -> pd.DataFrame:
    d = results.table("exp_algorithms")
    d = d[d.paths > 512]
    return pd.DataFrame(
        {
            "tree": [day(x) for x in d.date],
            "paths": d.paths,
            "algorithm": d.method.map(ALGORITHMS),
            "seconds": d.time,
            "gap": d.gap_bp.abs(),
            "ended": d.status.map(STATES),
        }
    ).reset_index(drop=True)


def _history(results: Results, tree: str) -> pd.DataFrame:
    h = results.table("exp_algorithms_history")
    return h[(h.per_regime == 4) & (h.date.map(day) == tree)]  # 4 per regime: the tree of 512 paths


def optimum(results: Results, tree: str) -> float:
    d = results.table("exp_algorithms")
    return float(d[(d.paths == 512) & (d.date.map(day) == tree)].v_star.iloc[0])


def hedging(results: Results, tree: str, what: str) -> pd.DataFrame:
    """Progressive hedging by iteration: its stopping measure, its distance to the optimum in bp, or
    its penalty as a multiple of the reference penalty of the tree."""
    h = _history(results, tree)
    h = h[h.method.isin(RULES)]
    if what == "stopping":
        value = h.crit
    elif what == "distance":
        value = h.objective - optimum(results, tree)
    else:
        value = h.rho / h[h.method == "PH fixed 1x"].rho.iloc[0]
    return pd.DataFrame({"iteration": h.iter, "series": h.method.map(RULES), "value": value})


BOUNDS = {"lower": "lower bound", "upper": "exact upper bound", "sample_mean": "mean of 8 simulated paths"}


def bounds(results: Results, tree: str) -> pd.DataFrame:
    """SDDP by iteration, as a distance to the optimum in bp."""
    h = _history(results, tree)
    h = h[h.method == "SDDP"][["iter", *BOUNDS]].rename(columns=BOUNDS)
    out = h.melt("iter", var_name="series", value_name="value").rename(columns={"iter": "iteration"})
    return out.assign(value=out.value - optimum(results, tree))


def algorithm_facts(results: Results) -> dict:
    d = results.table("exp_algorithms")
    small, large = d[d.paths == 512], d[d.paths > 512]
    ph = lambda t: t[t.method.str.startswith("PH")]
    adaptive = lambda t: t[t.method.str.startswith("PH adaptive")]
    sddp = small[small.method == "SDDP"]
    other = results.table("exp_algorithms_no_cvar")
    published = results.table("exp_algorithms_published_rule")
    wrong = ph(small)[ph(small).status == "Wrong"]
    return {
        "trees": small.date.nunique(),
        "sddp_iterations": (int(sddp.iterations.min()), int(sddp.iterations.max())),
        "sddp_seconds": float(d[d.method == "SDDP"].time.max()),
        "sddp_early_stop": (int(d.stat_stop_iter.min()), int(d.stat_stop_iter.max())),
        "ph_runs": len(ph(small)),
        "ph_converged": int((ph(small).status == "Converged").sum()),
        "ph_wrong": len(wrong),
        "ph_wrong_gap": (float(wrong.gap_bp.min()), float(wrong.gap_bp.max())),
        "wrong_trees": [day(x) for x in wrong.date.unique()],
        "no_cvar_wrong": int((ph(other).status == "Wrong").sum()),
        "no_cvar_adaptive": (
            len(adaptive(other)),
            int((adaptive(other).status == "Converged").sum()),
            float(adaptive(other).gap_bp.abs().max()),
        ),
        "published_wrong": int(((published.lam_ms > 0) & (published.status == "Wrong")).sum()),
        "large_paths": tuple(int(n) for n in sorted(large.paths.unique())),
        "large_ef": tuple(float(t) for t in large[large.method == "EF"].time.agg(["min", "max"])),
        "large_ph_minutes": tuple(float(t) / 60 for t in ph(large).time.agg(["min", "max"])),
        "large_ph_gap": tuple(float(g) for g in ph(large).gap_bp.agg(["min", "max"])),
    }
