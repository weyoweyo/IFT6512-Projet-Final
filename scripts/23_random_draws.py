"""How much do the results depend on the random draw, the shape of the tree and the costs left out?

Five methods use random numbers: a sample of scenarios every week (B2, CC, SP, SP-CVaR, SP-MS) and
a scenario tree (SP-MS). The other scripts use one draw. This script was added at the final review.
It repeats parts of the validation with other draws, uses validation dates only (the test period
has its own single run) and selects nothing.

trees     20 trees per date, as in E3c, but at the setting used by SP-MS (H = 4, lambda_ms = 0.05)
          instead of H = 3 and lambda_ms = 0.
sleeves   Model 3 alone, as in E3b, at lambda_ms = 0.05 with H = 3 and 4 and five draws; then the
          chosen setting again with the expected return of each sleeve reduced by its own average
          trading cost of the last two years, which the model leaves out (Section 4.4 of the report).
outcomes  Model 3 alone with H = 1 and 2 and only 4, 8 or 16 outcomes per node. In E3b a longer tree
          also has fewer outcomes per node (512, 22, 8 and 5), so the two effects are mixed there.
books     the five methods on 2013-2019 with four other seeds; draw 0 is the run of the report.

Usage:  uv run python scripts/23_random_draws.py [--quick] [--processes 4]
Writes results/draws/trees.csv, sleeves.csv, outcomes.csv and books.csv (about 17 minutes with 6 processes).
Every backtest of a full book has its line in RESEARCH_LOG.md, with the tag "draws".
"""

from __future__ import annotations

from dataclasses import asdict, replace

import numpy as np
import pandas as pd

from spmm import backtest
from spmm.cli import context, parser, show
from spmm.data.calendar import VALIDATION
from spmm.experiments.common import Context, close_trial, open_trial, pmap
from spmm.experiments.e3 import tree_at
from spmm.methods import make
from spmm.metrics import measures, score, sharpe, volatility
from spmm.models import multistage as ms
from spmm.models.tree import shape
from spmm.signals import Signals

RANDOM_METHODS = ("CC", "SP-MS", "SP-CVaR", "SP", "B2")  # the slowest first
DRAWS = 5  # draw 0 is the one of the report
COST_WEEKS = 104  # two years
THIN_TREES = ((1, 4), (2, 2), (2, 4), (2, 8))  # H, outcomes per node to each of the two market states


def other_draw(ctx: Context, draw: int) -> Context:
    """The same context with another base seed (draw 0: the seed of config.yaml)."""
    return replace(ctx, cfg=ctx.cfg.override(seeds={"base": int(ctx.cfg.seeds.base) + draw}))


class NetMeans(Signals):
    """The same signals, with the mean of each sleeve net of its own average past trading cost."""

    def mu(self, j: int, theta: float) -> np.ndarray:
        return super().mu(j, theta) - np.nanmean(self.Kc[max(0, j - 1 - COST_WEEKS) : j - 1], axis=0)


# ----------------------------------------------------------------------------- books
def _book(ctx: Context, item: tuple[str, int]) -> dict:
    name, draw = item
    eng = ctx.engine()
    eng.cfg = other_draw(ctx, draw).cfg  # sample and tree seeds; everything else is unchanged
    weeks, tag = (26, "quick") if ctx.quick else (None, "draws")
    params = asdict(eng.settings) | {"method": name, "label": f"draw-{draw}", "max_weeks": weeks}
    trial = open_trial(name, params, tag)
    res = backtest.run(eng, make(name), VALIDATION, max_weeks=weeks, params=params)
    m = measures(res, ctx.market, ctx.signals)
    close_trial(trial, name, m["S"], tag)
    return {"draw": draw} | m


def books(ctx: Context) -> pd.DataFrame:
    draws = range(1, 2 if ctx.quick else DRAWS)
    rows = pmap(_book, [(name, d) for name in RANDOM_METHODS for d in draws], ctx)
    path = ctx.out("e4") / "validation.csv"
    if path.exists():  # draw 0 is already there
        first = pd.read_csv(path)
        rows += [{"draw": 0} | r for r in first[first.method.isin(RANDOM_METHODS)].to_dict("records")]
    return pd.DataFrame(rows).sort_values(["method", "draw"]).reset_index(drop=True)


# ----------------------------------------------------------------------------- trees
def _trees(ctx: Context, item: tuple[str, int]) -> list[dict]:
    day, n = item
    st, rows = ctx.settings, []
    for k in range(1, n + 1):
        tree, d = tree_at(ctx, ctx.j_of(day), st.H, k, lam_ms=st.lam_ms)
        root = ms.solve_extensive(tree, d)
        _, cap = ms.root_mapping(root.a, d.gamma, d.L, float(ctx.cfg.multistage.min_leverage_cap))
        held = "".join(str(i) for i in np.flatnonzero(root.a > 1e-6))
        rows.append(
            {"date": day, "tree": k, "H": st.H, "lam_ms": st.lam_ms}
            | {"value": root.obj, "cash": root.w_root[0], "leverage": float(d.gamma @ root.a), "cap": cap}
            | {"held": held or "cash"}
        )
    return rows


def trees(ctx: Context) -> pd.DataFrame:
    dates, n = list(ctx.cfg.experiments.e3c_dates), int(ctx.cfg.experiments.e3c_trees)
    items = [(d, 5) for d in dates[:2]] if ctx.quick else [(d, n) for d in dates]
    return pd.DataFrame([r for rows in pmap(_trees, items, ctx) for r in rows])


# ----------------------------------------------------------------------------- sleeves
def _sleeves(ctx: Context, item: tuple[int, int, bool, int | None]) -> dict:
    """Model 3 alone, week by week: the loop of E3b with the costs of the sleeves shown apart."""
    H, draw, net, per_state = item
    c = other_draw(ctx, draw)
    s = c.signals
    if net:
        c = replace(c, signals=NetMeans(**vars(s)))
    weeks = c.market.cal.weeks(VALIDATION)[: 26 if c.quick else None]
    w_prev, rows = np.r_[1.0, np.zeros(5)], []
    for j in map(int, weeks):
        tree, d = tree_at(c, j, H, 1, per_state, w_prev, c.settings.lam_ms)
        w = ms.solve_extensive(tree, d).w_root
        rex, r0 = np.nan_to_num(s.Rex[j]), float(s.rf_week[j])
        rows.append(
            {
                "excess": float(w @ np.r_[1 + r0, 1 + rex + r0]) - 1 - r0,
                "expected": float(w[1:] @ c.signals.mu(j, c.settings.theta)),
                "own_cost": float(w[1:] @ np.nan_to_num(s.Kc[j])),
                "transfer": float(d.kappa @ np.abs(w[1:] - w_prev[1:])),
                "cash": w[0] > 1 - 1e-6,
            }
        )
        w_prev = ms.drift(w, rex, r0)
    g = pd.DataFrame(rows)
    e = g.excess.to_numpy()
    out = {"H": H, "outcomes": sum(shape(H, per_state)[0]), "lam_ms": c.settings.lam_ms, "draw": draw}
    out |= {"net_means": net, "weeks": len(g)}
    out |= {"S": score(e)[0], "sharpe": sharpe(e), "volatility": volatility(e), "cash_share": g.cash.mean()}
    return out | {f"{k}_bp": 1e4 * g[k].mean() for k in ("excess", "expected", "own_cost", "transfer")}


def sleeves(ctx: Context) -> pd.DataFrame:
    H = ctx.settings.H
    horizons = dict.fromkeys((H, 3))  # the selected horizon and H = 3, once each
    items = [(h, d, False, None) for h in horizons for d in range(1 if ctx.quick else DRAWS)]
    return pd.DataFrame(pmap(_sleeves, [*items, (H, 0, True, None)], ctx))


def outcomes(ctx: Context) -> pd.DataFrame:
    return pd.DataFrame(pmap(_sleeves, [(H, 0, False, n) for H, n in THIN_TREES], ctx))


# ----------------------------------------------------------------------------- all
def run(ctx: Context) -> dict[str, pd.DataFrame]:
    out, tables = ctx.out("draws"), {}
    for part in (trees, sleeves, outcomes, books):
        tables[part.__name__] = part(ctx)
        tables[part.__name__].to_csv(out / f"{part.__name__}.csv", index=False)
    return tables


if __name__ == "__main__":
    t = run(context(parser(__doc__).parse_args()))
    show(t["books"][["method", "draw", "net_annual_return", "volatility", "sharpe", "breach_freq"]])
    show(t["trees"].groupby("date", sort=False).held.value_counts().rename("trees").reset_index())
    show(pd.concat([t["sleeves"], t["outcomes"]]))
