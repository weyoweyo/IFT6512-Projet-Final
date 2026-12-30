"""The decision store of the lab: the inputs of 24 weekly decisions (memo 20 §3).

Called by ``build_bundle.py``, which writes, hashes and checks the files; it is not run alone.
The dates are those of the report's experiments (``the_24_dates``), all in 2013-2018.

What a visitor could work back from it was measured (progress.md §4, P20):

* the days of the scenario draws are left out. They would put a date on rescaled weekly returns that
  cover 85% of the trading days of the scenario pool, and no model needs them;
* no price, return or volume series is stored. The half-spread and fee per unit follow from the
  price of the day, so the price level on the 24 dates can be worked back from them.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SIZES = (50, 100, 250)  # scenario draws; each size has its own seed in the study
SEEN = 100  # the scenarios on which every chosen book is shown
BUDGET = 3_000_000  # bytes
LAST_DAY = pd.Timestamp("2019-12-31")
# Everything the store may hold, with the shape of one entry. A new array needs a line here, and a
# look at what it gives away.
ARRAYS = {
    "lab/inputs.npz": {
        "Z": (24, 5, 30),  # scores of the five sleeves
        "h": (24, 5, 30),  # sleeve portfolios
        "C_upper": (24, 435),  # shrunk correlation, above the diagonal
        "sig_hat": (24, 30),  # floored weekly volatility
        "sig_next": (24, 30),  # volatility of the next day
        "adv": (24, 30),  # 60-day median dollar volume
        "linear_cost": (24, 30),  # half-spread and fee per unit traded
        "pool_mean": (24, 30),  # weighted mean of the scenario pool before centring
    }
    | {f"week_{n}": (24, n, 30) for n in SIZES}  # drawn weeks, before centring, without their days
    | {f"sigma_{n}": (24, n) for n in SIZES},  # their volatility multipliers
    "lab/sleeves.npz": {
        "date": (None,),
        "regime": (None,),  # 1 when VIX is at or above the threshold
        "Rg": (None, 5),  # weekly return of each sleeve before costs
        "Kc": (None, 5),  # its trading cost
        "gamma": (None, 5),
        "kappa": (None, 5),
        "IC": (None, 5),
    },
    "lab/saved.npz": {
        "nav": (24, 7),
        "start": (24, 7, 30),
        "book": (24, 7, 30),
        "from_cash": (24, 7, 30),
        "allocation": (24, 6),
    },
    # What the page Methods says about the saved decisions. All of it follows from the arrays above and
    # the frozen code: it is stored so that the page needs no solver.
    "lab/explained.npz": {
        "usage_before": (24, 7, 24),  # share of each limit used by the book held before the decision
        "usage": (24, 7, 24),  # and by the chosen book
        "loss": (24, 7, SEEN),  # weekly loss of the chosen book in the scenarios of its week
        "broken": (24, 7, SEEN),  # 1 when a limit is broken after the week, before any forced trade
    },
}
TERMS = (  # columns of lab/terms.parquet: the parts of the objective, in basis points of NAV
    "date",
    "method",
    "gain_bp",  # expected gain, with the forecast that the method uses
    "cost_bp",  # cost of today's trades, as the models see it
    "fee_bp",  # fee on short ETF positions
    "variance_bp",  # B3: half of lambda_mv times the variance
    "cvar_bp",  # SP-CVaR, SP-MS: lambda times the CVaR of the loss
    "later_bp",  # what remains: forced trades of next week and penalties on broken limits
    "objective_bp",  # as the method reported it; missing for B1, which minimizes nothing
)


def tables(ctx, runs: dict) -> dict[str, object]:
    """The files of the store by name. ``runs`` holds the saved validation run of each method."""
    from spmm.experiments.common import the_24_dates

    dates = the_24_dates(ctx.market, ctx.cfg)
    js = [int(j) for j in dates.j]
    m, days = ctx.market, ctx.signals.pos[js]
    frame = pd.DataFrame(
        {
            "date": pd.DatetimeIndex(dates.date),
            "kind": dates.kind.to_numpy(),
            "j": js,
            "vix": m.panel.vix[days],
            "regime": [m.regime(int(t)) for t in days],
            "rf": m.panel.rf[days],
        }
    )
    files = {
        "lab/dates.parquet": frame,
        "lab/inputs.npz": _inputs(ctx, js),
        "lab/sleeves.npz": _sleeves(ctx),
        "lab/saved.npz": _saved(ctx, js, runs),
    }
    files["lab/terms.parquet"], files["lab/explained.npz"] = _explained(ctx, js, runs)
    faults = contents(files)
    if faults:
        raise ValueError("; ".join(faults))
    return files


def contents(files: dict[str, object]) -> list[str]:
    """Is there anything in the store that is not on the list, or that is later than 2019?"""
    out = []
    for name, allowed in ARRAYS.items():
        held = files[name]
        out += [
            f"{name} holds {extra}, which is not on the list" for extra in sorted(set(held) - set(allowed))
        ]
        out += [f"{name} misses {gone}" for gone in sorted(set(allowed) - set(held))]
        for key in set(held) & set(allowed):
            shape, wanted = np.shape(held[key]), allowed[key]
            if len(shape) != len(wanted) or any(
                w not in (None, s) for s, w in zip(shape, wanted, strict=True)
            ):
                out.append(f"{name}: {key} has the shape {shape}")
    if pd.Timestamp(files["lab/sleeves.npz"]["date"].max()) > LAST_DAY:
        out.append("the sleeve history goes beyond validation")
    dates = files["lab/dates.parquet"]
    if list(dates.columns) != ["date", "kind", "j", "vix", "regime", "rf"] or len(dates) != 24:
        out.append("lab/dates.parquet is not the table of the 24 dates")
    elif dates.date.max() > LAST_DAY:
        out.append("a stored date goes beyond validation")
    terms = files["lab/terms.parquet"]
    if tuple(terms.columns) != TERMS or len(terms) != 24 * 7 or set(terms.date) != set(dates.date):
        out.append("lab/terms.parquet is not the table of the 24 dates and seven methods")
    return out


def _inputs(ctx, js: list[int]) -> dict[str, np.ndarray]:
    from spmm.costs import spread_and_fee
    from spmm.scenarios import raw_pool
    from spmm.seeds import rng

    s, m, st = ctx.signals, ctx.market, ctx.settings
    days = [int(s.pos[j]) for j in js]
    out = {
        "Z": s.Z[js],
        "h": s.h[js],
        "C_upper": s.C[js][:, *np.triu_indices(30, 1)],
        "sig_hat": s.sig_hat[js],
        "sig_next": m.risk.sig_next[days],
        "adv": m.adv[days],
        "linear_cost": np.array([np.sum(spread_and_fee(m, t), axis=0) for t in days]),
        "pool_mean": np.zeros((len(js), 30)),
    }
    out |= {f"week_{n}": np.zeros((len(js), n, 30)) for n in SIZES}
    out |= {f"sigma_{n}": np.zeros((len(js), n)) for n in SIZES}
    for i, t in enumerate(days):
        pool = raw_pool(m, t)
        weights = pool.weights(st.b, st.tau)
        out["pool_mean"][i] = weights @ pool.week
        for n in SIZES:  # the seed and the draw of ``WeekContext.sample`` and ``scenarios.sample``
            g = rng(str(m.date(t).date()), "weekly-sample", 0, n, base=int(ctx.cfg.seeds.base))
            drawn = g.choice(len(weights), size=n, replace=True, p=weights)
            out[f"week_{n}"][i], out[f"sigma_{n}"][i] = pool.week[drawn], pool.sigma[drawn]
    return out


def _sleeves(ctx) -> dict[str, np.ndarray]:
    s, m = ctx.signals, ctx.market
    return {
        "date": s.dates.to_numpy().astype("datetime64[D]"),
        "regime": np.array([m.regime(int(t)) for t in s.pos], dtype=np.int8),
        "Rg": s.Rg,
        "Kc": s.Kc,
        "gamma": s.gamma,
        "kappa": s.kappa,
        "IC": s.IC,
    }


def _saved(ctx, js: list[int], runs: dict) -> dict[str, np.ndarray]:
    """The study's own decision of each week, and the same week solved from cash by the study's engine."""
    from spmm.methods import METHODS, decision_sleeve_returns, make
    from spmm.models.multistage import drift

    engine, nav0 = ctx.engine(), float(ctx.cfg.fund.nav)
    shape = (len(js), len(METHODS), 30)
    out = {name: np.zeros(shape) for name in ("start", "book", "from_cash")}
    out |= {"nav": np.zeros(shape[:2]), "allocation": np.zeros((len(js), 6))}
    for k, method in enumerate(METHODS):
        run = runs[method]
        rows = {int(j): w for w, j in enumerate(run.weekly.j)}
        for i, j in enumerate(js):
            w = rows[j]
            out["nav"][i, k] = run.weekly.nav_t[w]
            out["start"][i, k], out["book"][i, k] = run.books["x0"][w], run.books["target"][w]
            out["from_cash"][i, k] = make(method).solve(engine.week(j, nav0, np.zeros(30))).x
            if method != "SP-MS":
                continue
            out["allocation"][i] = np.r_[1.0, np.zeros(5)]  # the fund starts in cash
            if w > 0:  # last week's allocation, moved by the sleeve returns since: known on the day
                before = run.weekly.iloc[w - 1]
                root = np.array([before.m_ms_cash, *(before[f"m_ms_a{s}"] for s in range(5))])
                gains, cash = decision_sleeve_returns(ctx.signals, ctx.market, before.j, j)
                out["allocation"][i] = drift(root, gains, cash)
    return out


def _explained(ctx, js: list[int], runs: dict) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """The saved decisions in numbers: parts of the objective, use of the limits, loss by scenario.

    Nothing is solved again except the cheapest forced trades of a scenario that breaks a limit
    (``recourse_losses``). SP-MS is judged as it saw the week: with the sleeve weights and the leverage
    cap that its tree gave. The use of the limits is always that of the fund's own limits.
    """
    from spmm.methods import METHODS
    from spmm.models.chance import breach_matrix
    from spmm.models.multistage import root_mapping
    from spmm.models.twostage import recourse_losses

    engine, st, cfg = ctx.engine(), ctx.settings, ctx.cfg
    shape = (len(js), len(METHODS))
    out = {name: np.zeros((*shape, 24)) for name in ("usage_before", "usage")}
    out |= {"loss": np.zeros((*shape, SEEN)), "broken": np.zeros((*shape, SEEN), dtype=np.int8)}
    rows = []
    for k, method in enumerate(METHODS):
        run = runs[method]
        place = {int(j): w for w, j in enumerate(run.weekly.j)}
        for i, j in enumerate(js):
            saved, x0 = run.weekly.iloc[place[j]], run.books["x0"][place[j]]
            x = run.books["target"][place[j]]
            week = engine.week(j, float(saved.nav_t), x0)
            alpha, cap = week.alpha(), None
            if method == "SP-MS":
                root, cap = np.array([saved[f"m_ms_a{s}"] for s in range(5)]), float(saved.m_leverage_cap)
                weights, _ = root_mapping(root, ctx.signals.gamma[j], float(cfg.limits.leverage), 0.0)
                alpha = week.alpha(weights)
            fund = week.inputs().limits
            out["usage_before"][i, k], out["usage"][i, k] = fund.usage(x0), fund.usage(x)
            inp = week.inputs(alpha=alpha, leverage_cap=cap)  # as the model of this method sees the week

            traded, short = np.abs(x - x0), np.maximum(-x, 0.0)
            today = float(inp.c @ traded + inp.f @ short)
            scen = week.sample(alpha, SEEN)
            out["loss"][i, k], _ = recourse_losses(inp, scen, x, 1.0 + scen.R @ x - today)
            out["broken"][i, k] = breach_matrix(x, inp, scen).max(axis=1) > 1e-9

            gain, cost, fee = float(alpha @ x), float(inp.c @ traded), float(inp.f @ short)
            variance = 0.5 * st.lam_mv * float(x @ inp.Sigma @ x) if method == "B3" else 0.0
            cvar = st.lam * float(saved.m_cvar_pred) if method in ("SP-CVaR", "SP-MS") else 0.0
            objective = np.nan if method == "B1" else float(saved.m_obj_bp)
            parts = 1e4 * np.array([gain, cost, fee, variance, cvar])
            later = objective - (parts[1:].sum() - parts[0])
            rows.append((ctx.signals.dates[j], method, *parts, later, objective))
    return pd.DataFrame(rows, columns=list(TERMS)), out
