"""Recompute the numbers that the report quotes inside its sentences.

Usage:  uv run python scripts/93_report_numbers.py
Writes reports/tables/text_numbers.csv: section of the report, statement, value, unit. The tables
have their own script (91_report_tables.py). The numbers are read or computed from the raw results
in results/; only the count of weeks in which SP-CVaR opens a book from cash needs new solves (about
20 seconds). The notebook calls build(ctx, root, out) on a run folder and shows its numbers beside
the submitted ones.
"""

from __future__ import annotations

import argparse
import itertools
import json
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from spmm.baselines import b1
from spmm.data.panel import RawData, repaired_futures_return, roll_windows, zero_excess_return
from spmm.experiments.common import Context, load_context, the_24_dates
from spmm.experiments.e3 import tree_at
from spmm.limits import build_limits
from spmm.methods import Settings, make
from spmm.metrics import GROUPS, annual_return, sharpe, sharpe_difference_test
from spmm.models import multistage, twostage
from spmm.paths import RESULTS, ROOT
from spmm.scenarios import raw_pool, weighted_quantile
from spmm.universe import IX, RATES_FUT, SLEEVES, TICKERS, ZERO_MATURITY

OUT = ROOT / "reports" / "tables"
NAME = "text_numbers.csv"
METHODS = ("B1", "B2", "B3", "CC", "SP", "SP-CVaR", "SP-MS")
AT_LIMIT = 0.999  # a limit counts as reached when at least 99.9% of it is used
TREASURY_ROWS = {"3", "14"}  # net Treasury exposure, long and short, among the 24 limits (0 to 23)
MISSED_ROLLS = {"2013-12-17": ("ZN=F", "ZB=F"), "2015-09-15": ("ZN=F", "ZB=F")}  # outside the repaired days
Row = tuple[str, str, float, str]  # section, statement, value, unit


# ----------------------------------------------------------------------------- raw results
def chosen_settings(ctx: Context, root: Path) -> Settings:
    """Settings selected by the run in ``root`` (a quick run keeps them in the folder above)."""
    for folder in (root, root.parent):
        path = folder / "selected.json"
        if path.exists():
            chosen = json.loads(path.read_text())["settings"]
            known = {k: v for k, v in chosen.items() if k in Settings.__dataclass_fields__}
            return ctx.settings.with_(**known)
    return ctx.settings


def weekly(root: Path, run: str) -> pd.DataFrame:
    """One row per decision of a saved backtest, with its year."""
    w = pd.read_parquet(root / run / "weekly.parquet")
    return w.assign(year=pd.DatetimeIndex(w.date).year)


def excess_returns(root: Path, run: str) -> pd.DataFrame:
    """Return and excess return of each complete week, from one execution day to the next."""
    w = weekly(root, run)
    d = pd.read_parquet(root / run / "daily.parquet")
    cash = (1 + (d.rf_pnl / d.nav.shift(1)).fillna(0)).cumprod()
    days = list(pd.DatetimeIndex(w.exe_date))
    if d.index[-1] > days[-1] and run.endswith("_test"):
        days.append(d.index[-1])  # the last test week ends on the last day of the file
    ret = d.nav.reindex(days).pct_change().to_numpy()[1:]
    rf = cash.reindex(days).pct_change().to_numpy()[1:]
    return pd.DataFrame({"ret": ret, "rf": rf, "excess": ret - rf, "stress": w.regime.to_numpy()[: len(ret)]})


def gains(root: Path, run: str) -> pd.DataFrame:
    """Gain of each class of instruments per calendar year, in % of the NAV of the day before."""
    d = pd.read_parquet(root / run / "daily.parquet")
    by_day = pd.DataFrame(np.load(root / run / "books.npz")["contrib"], index=d.index)
    groups = GROUPS | {"gold and silver": ("GLD", "SLV"), "all instruments": TICKERS}
    by_class = {name: by_day[[IX[t] for t in members]].sum(axis=1) for name, members in groups.items()}
    return 100 * pd.DataFrame(by_class).groupby(d.index.year).sum()


def binding_limits(ctx: Context, root: Path, run: str) -> np.ndarray:
    """Share of the weeks in which each of the 24 limits is reached by the chosen book."""
    w, books = weekly(root, run), np.load(root / run / "books.npz")["target"]
    used = [
        build_limits(ctx.market, int(ctx.market.cal.dec_pos[j]), nav).usage(x)
        for j, nav, x in zip(w.j, w.nav_t, books, strict=True)
    ]
    return (np.array(used) >= AT_LIMIT).mean(axis=0)


# ----------------------------------------------------------------------------- one function per section
def data(ctx: Context, root: Path) -> Iterator[Row]:
    cal, m = ctx.market.cal, ctx.market
    start = cal.first_on_or_after(m.cfg.sample.start)
    first = cal.traded("validation")[0]
    burn = [m.regime(int(t)) for t in cal.dec_pos[start:first]]
    val = [m.regime(int(t)) for t in cal.dec_pos[cal.traded("validation")]]
    yield "2.1", "burn-in decisions", len(burn), ""
    yield "2.1", "burn-in decisions in stress", 100 * np.mean(burn), "%"
    yield "2.1", "validation decisions", len(val), ""
    yield "2.1", "validation decisions in stress", sum(val), ""
    rf = pd.Series(m.panel.rf, index=pd.DatetimeIndex(m.panel.dates))
    yield "2.1", "bill rate of December 2019, monthly file, per year", 1200 * rf["2019-12"].sum(), "%"
    vix = the_24_dates(m, m.cfg).query("kind == 'stress'").vix.min()
    yield "5.1", "VIX of the twelfth stress date", vix, ""


def missed_rolls(ctx: Context, root: Path) -> Iterator[Row]:
    """Two contract changes that the repair of the futures series did not cover, and their effect."""
    cfg, raw, dates = ctx.cfg, RawData.from_files(), pd.DatetimeIndex(ctx.market.panel.dates)
    curve = raw.gsw.reindex(dates.union(raw.gsw.index)).ffill().reindex(dates)
    false_moves = {}
    for ticker in ("ZN=F", "ZB=F"):
        r = raw.yahoo[ticker]["Close"].reindex(dates).ffill().pct_change(fill_method=None)
        similar = zero_excess_return(ZERO_MATURITY[ticker], curve, float(cfg.roll.zero_dt), 0.25)
        window, _ = roll_windows(str(raw.futures.loc[ticker, "roll_anchor"]), dates)
        _, slope = repaired_futures_return(r, similar, window, 250, 120)
        for day in (d for d, names in MISSED_ROLLS.items() if ticker in names):
            false_moves[day, ticker] = (r[day], (r - slope * similar)[day])
            yield "6", f"unexplained return of {ticker} on {day}", 1e4 * false_moves[day, ticker][1], "bp"
    ranking = []
    for m in METHODS:
        run = f"e4/{m}_validation"
        if not (root / run).exists():
            continue
        days = pd.read_parquet(root / run / "daily.parquet").index
        gain = np.load(root / run / "books.npz")["contrib"]
        effect = {
            (day, ticker): gain[days.get_loc(pd.Timestamp(day)), IX[ticker]] / r * false
            for (day, ticker), (r, false) in false_moves.items()
            if pd.Timestamp(day) in days
        }
        yield (
            "6",
            f"validation: effect of the missed contract changes on the NAV of {m}",
            100 * sum(effect.values()),
            "%",
        )
        x, executed = excess_returns(root, run), pd.DatetimeIndex(weekly(root, run).exe_date)
        repaired = x[
            ["ret", "excess"]
        ].copy()  # each false gain is taken out of the week that contains its day
        for (day, _), e in effect.items():
            repaired.loc[executed.searchsorted(pd.Timestamp(day)) - 1] -= e
        ranking.append(
            (sharpe(x.excess), sharpe(repaired.excess), annual_return(x.ret), annual_return(repaired.ret))
        )
    rank = np.argsort(np.argsort(np.array(ranking), axis=0), axis=0)
    for k, name in ((0, "Sharpe ratio"), (2, "return per year")):
        changed = (rank[:, k] != rank[:, k + 1]).sum()
        yield "6", f"validation: methods whose rank by {name} changes without them", changed, ""


def forecast_and_noise(ctx: Context, root: Path) -> Iterator[Row]:
    """The gain that a book expects against the weekly volatility that its covariance matrix gives."""
    engine = ctx.engine()
    for m in ("B3", "CC", "SP-CVaR"):
        run, ratio = f"e4/{m}_validation", []
        if not (root / run).exists():
            continue
        w, books = weekly(root, run), np.load(root / run / "books.npz")["target"]
        for j, nav, x in zip(w.j, w.nav_t, books, strict=True):
            if np.abs(x).sum() > 1e-9:
                week = engine.week(int(j), nav, x, {})
                sigma = ctx.market.risk.weekly_cov(week.t, ctx.signals.C[int(j)])
                ratio.append(week.alpha() @ x / np.sqrt(x @ sigma @ x))
        name = f"validation: {m}, expected gain of the week over its volatility, mean"
        yield "6", name, 100 * np.mean(ratio), "%"


def scenarios(ctx: Context, root: Path) -> Iterator[Row]:
    q = pd.read_csv(root / "e0" / "qlike.csv")
    yield (
        "5.1",
        "instruments whose volatility is best forecast with phi = 0.94",
        (q.best == "phi=0.94").sum(),
        "",
    )
    t = pd.read_csv(root / "e0" / "tickloss.csv")
    yield (
        "3",
        "worst (b, tau) against the best: VaR forecast loss",
        100 * (t.loss.max() / t.loss.min() - 1),
        "%",
    )
    yield "3", "weeks worse than the 5% VaR forecast", 100 * t[t.chosen].hit_rate.iloc[0], "%"
    m, s, st = ctx.market, ctx.signals, ctx.settings
    val = m.cal.traded("validation")
    for name, j in (("first", val[0]), ("last", val[-1])):
        yield "3", f"scenarios in the pool, {name} validation week", len(raw_pool(m, int(s.pos[j])).days), ""
    drift, alpha, top = [], [], {"calm": [], "stress": []}
    for r in the_24_dates(m, ctx.cfg).itertuples():
        raw = raw_pool(m, int(s.pos[r.j]))
        psi = raw.weights(st.b, st.tau)
        drift.append(np.abs(psi @ raw.week))
        alpha.append(np.abs(s.alpha(int(r.j), st.theta)))
        top[r.kind].append(weighted_quantile(raw.sigma, psi, 0.99))
    yield "3", "mean size of the weighted mean of past weeks on the 24 dates", 1e4 * np.mean(drift), "bp"
    yield "3", "largest weighted mean of past weeks on the 24 dates", 1e4 * np.max(drift), "bp"
    yield "3", "mean size of the forecast alpha on the 24 dates", 1e4 * np.mean(alpha), "bp"
    for kind, q in top.items():
        yield "5.2", f"99% quantile of the volatility multiplier, {kind} dates", np.mean(q), "x"


def sizes(ctx: Context, root: Path) -> Iterator[Row]:
    """Rows and columns of the two linear programs whose size is quoted."""
    j = int(ctx.market.cal.traded("validation")[0])
    week = ctx.engine().week(j, float(ctx.cfg.fund.nav), np.zeros(30), {})
    inp = week.inputs()
    sample = week.sample(inp.alpha, ctx.settings.n)
    lp, _ = twostage.build_model(inp, sample, ctx.settings.lam, ctx.settings.beta, True)
    tree, data = tree_at(ctx, j, 3)
    ef, _ = multistage.extensive_form(tree, data)
    for section, name, model in (
        ("4.3", f"two-stage LP, N = {len(sample)}", lp),
        ("4.5", "tree LP, H = 3", ef),
    ):
        yield section, f"{name}: variables", model.shape[1], ""
        yield section, f"{name}: constraints", model.shape[0], ""


def chance(ctx: Context, root: Path) -> Iterator[Row]:
    e = pd.read_csv(root / "e1" / "raw.csv")
    free = e[e.form == "plain"].groupby("kind").out_of_sample.mean()
    for kind, v in free.items():
        yield "5.2", f"breach probability without the constraint, {kind}", 100 * v, "%"
    ab = e[e.form.isin(["A", "B"])]
    for (form, eps), g in ab.groupby(["form", "eps"]):
        yield "5.2", f"form {form}, eps = {eps:g}: dates above eps", (g.out_of_sample > eps).sum(), ""
    mean = ab.groupby(["eps", "kind", "form"])[["out_of_sample", "cost_of_constraint_bp"]].mean()
    b, a = mean.xs("B", level="form"), mean.xs("A", level="form")
    for col, what in (("out_of_sample", "breach probability"), ("cost_of_constraint_bp", "cost")):
        ratio = b[col] / a[col]
        yield "5.2", f"{what} of form B over form A, lowest", ratio.min(), "x"
        yield "5.2", f"{what} of form B over form A, highest", ratio.max(), "x"
    calm, stress = mean.out_of_sample.xs("calm", level="kind"), mean.out_of_sample.xs("stress", level="kind")
    yield "5.2", "breach probability on stress over calm dates, lowest", (stress / calm).min(), "x"
    yield "5.2", "breach probability on stress over calm dates, highest", (stress / calm).max(), "x"


def two_stage(ctx: Context, root: Path) -> Iterator[Row]:
    v = pd.read_csv(root / "e2a" / "raw.csv").groupby("date").v_star_bp.first()
    yield "5.3", "dates on which the best book from cash is empty", (v.abs() < 1e-6).sum(), ""
    r = pd.read_csv(root / "e2b" / "raw.csv")
    ordered = (r.WS_bp <= r.RP_bp + 1e-3) & (r.RP_bp <= r.EEV_bp + 1e-3)
    yield "5.4", "weeks with WS <= RP <= EEV", ordered.sum(), ""
    yield "5.4", "median VSS", r.VSS_bp.median(), "bp"
    yield "5.4", "weeks with a VSS above 0.01 bp", 100 * (r.VSS_bp > 0.01).mean(), "%"
    for period in ("validation", "test"):
        if (root / f"e4/SP_{period}").exists():
            a, b = (excess_returns(root, f"e4/{m}_{period}").ret for m in ("SP", "B2"))
            yield "5.4", f"correlation of the weekly returns of SP and B2, {period}", a.corr(b), ""
    w = weekly(root, "e4/SP_validation")
    years = len(w) / 52
    yield "5.4", "SP: cheapest way back inside the limits, per year", 1e4 * w.forced_cost.sum() / years, "bp"


def risk_aversion(ctx: Context, root: Path) -> Iterator[Row]:
    s = pd.read_csv(root / "e2c" / "summary.csv")
    for lam in sorted(s[s.recourse].lam):
        w = weekly(root, f"e2c/lam{lam:g}_recourse")
        yield "5.5", f"lambda = {lam:g}: weeks at a limit", 100 * (w.usage_max_target >= AT_LIMIT).mean(), "%"
        yield (
            "5.5",
            f"lambda = {lam:g}: median of the largest limit use",
            100 * w.usage_max_target.median(),
            "%",
        )
        if lam < 0.1:  # above, both books are always empty
            a, b = (excess_returns(root, f"e2c/lam{lam:g}_{kind}").excess for kind in ("static", "recourse"))
            gap, p = sharpe_difference_test(a, b)
            yield "5.5", f"lambda = {lam:g}: Sharpe ratio of the static version minus recourse", gap, ""
            yield "5.5", f"lambda = {lam:g}: Sharpe ratio, static minus recourse, p-value", p, ""
            r = {
                kind: s[(s.lam == lam) & (s.recourse == kind)].net_annual_return.item()
                for kind in (False, True)
            }
            yield (
                "5.5",
                f"lambda = {lam:g}: yearly loss of the static version over recourse",
                r[False] / r[True],
                "x",
            )
    engine, method, opened = ctx.engine(), make("SP-CVaR"), 0
    weeks = ctx.market.cal.traded("validation")[: 26 if ctx.quick else None]
    for j in weeks:
        week = engine.week(int(j), float(ctx.cfg.fund.nav), np.zeros(30), {})
        opened += np.abs(method.solve(week).x).sum() > 1e-9
    yield "5.5", f"SP-CVaR: weeks of {len(weeks)} in which it would open a book from cash", opened, ""
    w = weekly(root, "e4/SP-CVaR_validation")
    held = np.abs(np.load(root / "e4/SP-CVaR_validation/books.npz")["target"]).sum(axis=1) > 1e-9
    yield "5.5", "SP-CVaR: empty weeks before the first position", held.argmax(), ""
    for year, lev in w.groupby("year").leverage.mean().items():
        yield "5.5", f"SP-CVaR: mean leverage in {year}", lev, "x"


def algorithms(ctx: Context, root: Path) -> Iterator[Row]:
    t = pd.read_csv(root / "e3a" / "summary.csv")
    sd = t[t.method == "SDDP"]
    yield "5.6", "SDDP: fewest iterations", sd.iterations.min(), ""
    yield "5.6", "SDDP: most iterations", sd.iterations.max(), ""
    yield "5.6", "SDDP: longest time", sd.time.max(), "s"
    yield "5.6", "SDDP: largest gap", sd.gap_bp.abs().max(), "bp"
    yield "5.6", "SDDP: first stop of the statistical test, earliest", sd.stat_stop_iter.min(), "iteration"
    yield "5.6", "SDDP: first stop of the statistical test, latest", sd.stat_stop_iter.max(), "iteration"
    wrong = t[t.method.str.startswith("PH adaptive") & (t.status == "Wrong")]
    if len(wrong):
        yield "5.6", "adaptive PH, wrong stops: smallest gap", wrong.gap_bp.min(), "bp"
        yield "5.6", "adaptive PH, wrong stops: largest gap", wrong.gap_bp.max(), "bp"
    good = t[t.method.str.startswith("PH") & (t.status == "Converged")]
    if len(good):
        yield "5.6", "PH, runs that converged: largest gap in absolute value", good.gap_bp.abs().max(), "bp"
    h = pd.read_parquet(root / "e3a" / "history.parquet")
    h = h[h.method.str.startswith("PH adaptive")]
    keys = ["date", "per_regime", "method"]
    growth = (h.groupby(keys).rho.max() / h.groupby(keys).rho.first()).rename("growth").reset_index()
    growth = growth.merge(t[[*keys, "status"]], on=keys)
    for name, status in (("converged", "Converged"), ("stopped at a wrong point", "Wrong")):
        g = growth[growth.status == status]
        if len(g):
            yield "5.6", f"growth of the adaptive penalty, runs that {name}, smallest", g.growth.min(), "x"
            yield "5.6", f"growth of the adaptive penalty, runs that {name}, largest", g.growth.max(), "x"

    ef = t[t.method == "EF"]
    rate = [float(ctx.market.panel.rf[ctx.market.cal.dec_pos[ctx.j_of(d)]]) for d in ef.date]
    # holding cash for three weeks of five days: a sure gain, which also lowers the CVaR term
    interest = 1e4 * ((1 + np.array(rate)) ** 15 - 1) * (1 + ctx.settings.lam_ms)
    yield (
        "5.6",
        f"trees of {len(ef)} whose best plan only earns the interest on cash",
        (np.abs(ef.v_star + interest) < 0.01).sum(),
        "",
    )
    if (root / "e3a_lambda0" / "summary.csv").exists():
        yield from algorithms_without_cvar(pd.read_csv(root / "e3a_lambda0" / "summary.csv"))
    if (root / "e3a_published_rule" / "summary.csv").exists():
        yield from published_rule(pd.read_csv(root / "e3a_published_rule" / "summary.csv"))


def algorithms_without_cvar(t: pd.DataFrame) -> Iterator[Row]:
    """The check of 22_e3a_lambda0.py: the four 512-path trees again with lambda_ms = 0."""
    what = "lambda_ms = 0, 512 paths"
    cash = t[t.method == "EF"].set_index("date").root_cash
    yield "5.6", f"{what}: dates whose best plan takes risk", (cash < 1 - 1e-6).sum(), ""
    for day, share in cash[cash < 1 - 1e-6].items():
        yield "5.6", f"{what}: money in the sleeves on {day}, as a multiple of the wealth", 1 - share, "x"
    sd = t[t.method == "SDDP"]
    yield "5.6", f"{what}: SDDP, fewest iterations", sd.iterations.min(), ""
    yield "5.6", f"{what}: SDDP, most iterations", sd.iterations.max(), ""
    yield "5.6", f"{what}: SDDP, largest gap", sd.gap_bp.abs().max(), "bp"
    for kind in ("fixed", "adaptive"):
        ph = t[t.method.str.startswith(f"PH {kind}")]
        yield "5.6", f"{what}: PH {kind}, runs", len(ph), ""
        yield "5.6", f"{what}: PH {kind}, runs that converged", (ph.status == "Converged").sum(), ""
        yield (
            "5.6",
            f"{what}: PH {kind}, runs that stopped at a wrong point",
            (ph.status == "Wrong").sum(),
            "",
        )
        yield "5.6", f"{what}: PH {kind}, largest gap in absolute value", ph.gap_bp.abs().max(), "bp"


def published_rule(t: pd.DataFrame) -> Iterator[Row]:
    """The check of 24_ph_published_rule.py: the adaptive rule with the two tests of the paper."""
    statuses = (
        ("that converged", "Converged"),
        ("that stopped at a wrong point", "Wrong"),
        ("at the iteration limit", "Limit"),
        ("whose paths still disagree at the limit", "Infeasible"),
    )
    for lam_ms, runs in t.groupby("lam_ms", sort=False):
        what = f"adaptive rule as published, lambda_ms = {lam_ms:g}"
        yield "5.6", f"{what}: runs", len(runs), ""
        for name, status in statuses:
            yield "5.6", f"{what}: runs {name}", (runs.status == status).sum(), ""
        wrong = runs[runs.status == "Wrong"]
        if len(wrong):
            yield "5.6", f"{what}, wrong stops: smallest gap", wrong.gap_bp.min(), "bp"
            yield "5.6", f"{what}, wrong stops: largest gap", wrong.gap_bp.max(), "bp"
        good = runs[runs.status == "Converged"]
        if len(good):
            yield (
                "5.6",
                f"{what}, runs that converged: largest gap in absolute value",
                good.gap_bp.abs().max(),
                "bp",
            )
            yield "5.6", f"{what}, runs that converged: most iterations", good.iterations.max(), ""


def stages(ctx: Context, root: Path) -> Iterator[Row]:
    c = pd.read_csv(root / "e3c" / "raw.csv")
    a = c[[f"a{k}" for k in range(5)]].to_numpy()
    c = c.assign(weight=a.max(axis=1), sleeve=np.where(a.max(axis=1) > 1e-6, a.argmax(axis=1), -1))
    by = c.groupby("date")
    yield "5.7", "most sleeves held at the root of a tree", (a > 1e-6).sum(axis=1).max(), ""
    yield "5.7", "dates with the same sleeve on every tree", (by.sleeve.nunique() == 1).sum(), ""
    for k, name in enumerate(("only cash", *SLEEVES), start=-1):
        yield "5.7", f"dates whose root holds {name}", (by.sleeve.first() == k).sum(), ""
    held = c[c.sleeve >= 0].groupby("date").weight
    yield "5.7", "smallest mean weight of the sleeve held", held.mean().min(), "x"
    yield "5.7", "largest mean weight of the sleeve held", held.mean().max(), "x"
    leverage = c[c.sleeve >= 0].L_t
    yield "5.7", "smallest leverage of a tree that holds a sleeve", leverage.min(), "x"
    yield "5.7", "largest leverage of a tree that holds a sleeve", leverage.max(), "x"
    yield "5.7", "largest spread of the weight across trees", 100 * (held.std() / held.mean()).max(), "%"
    yield "5.7", "largest standard deviation of the optimal value", by.value.std().max(), "bp"
    first = root / "e3c_lam_ms_0.05" / "raw.csv"  # the first version of the test, kept beside the final one
    if first.exists():
        b = pd.read_csv(first)
        only_cash = (b[[f"a{k}" for k in range(5)]] < 1e-6).all(axis=1)
        yield "5.7", f"trees of {len(b)} whose root holds only cash at lambda_ms = 0.05", only_cash.sum(), ""
    s = pd.read_csv(root / "e3b" / "summary.csv")
    cash = s.cash_share > 1 - 1e-9
    yield "5.7", "settings (H, lambda_ms) always in cash", cash.sum(), ""
    yield "5.7", "other settings that lost against cash", (s[~cash].mean_excess < 0).sum(), ""


def draws(ctx: Context, root: Path) -> Iterator[Row]:
    """The checks of 23_random_draws.py: other draws, thin trees, costs that Model 3 leaves out."""
    folder = root / "draws"
    if not (folder / "books.csv").exists():
        return
    t = pd.read_csv(folder / "trees.csv")
    cash = t.held.eq("cash").groupby(t.date).mean()
    what = "Model 3 at the setting of SP-MS"
    yield (
        "5.7",
        f"{what}: dates on which some trees take risk and others hold only cash",
        (cash.between(0, 1, inclusive="neither").sum()),
        "",
    )
    yield "5.7", f"{what}: largest leverage asked by a tree", t.leverage.max(), "x"
    s = pd.read_csv(folder / "sleeves.csv")
    chosen = s[(s.H == ctx.settings.H) & (s.draw == 0)]
    plain, net = chosen[~chosen.net_means].iloc[0], chosen[chosen.net_means].iloc[0]
    for column, name in (
        ("excess_bp", "return against cash"),
        ("expected_bp", "gain expected by the model"),
        ("own_cost_bp", "trading costs inside the sleeves"),
        ("transfer_bp", "cost of moving money between sleeves"),
    ):
        yield "5.7", f"{what}, mean week: {name}", plain[column], "bp"
    yield "5.7", f"{what}, forecast minus the sleeves' costs: weeks only in cash", 100 * net.cash_share, "%"
    other = s[~s.net_means & (s.draw > 0) & (s.H == ctx.settings.H)].excess_bp
    if len(other):
        yield "5.7", f"{what}, mean week, the other draws: smallest loss against cash", -other.max(), "bp"
        yield "5.7", f"{what}, mean week, the other draws: largest loss against cash", -other.min(), "bp"
    s = s[~s.net_means].drop_duplicates(["draw", "H"]).pivot(index="draw", columns="H", values="S")
    yield "5.7", "draws other than the first", (s.index > 0).sum(), ""
    H = ctx.settings.H
    if H != 3 and {3, H} <= set(s.columns):  # a run that selects H = 3 has nothing to compare
        yield (
            "5.7",
            f"draws other than the first in which H = 3 scores better than H = {H}",
            ((s[3] > s[H])[s.index > 0].sum()),
            "",
        )
    for r in pd.read_csv(folder / "outcomes.csv").itertuples():
        name = f"lambda_ms = {r.lam_ms:g}, H = {r.H}, {r.outcomes} outcomes per node: weeks only in cash"
        yield "5.7", name, 100 * r.cash_share, "%"
    for m, g in pd.read_csv(folder / "books.csv").groupby("method"):
        for column, name, scale, unit in (
            ("sharpe", "Sharpe ratio", 1, ""),
            ("net_annual_return", "return per year", 100, "%"),
            ("breach_freq", "weeks above a limit", 100, "%"),
        ):
            yield "5.8", f"validation, five random draws: {m}, lowest {name}", scale * g[column].min(), unit
            yield "5.8", f"validation, five random draws: {m}, highest {name}", scale * g[column].max(), unit


def comparison(ctx: Context, root: Path) -> Iterator[Row]:
    for period in ("validation", "test"):
        runs = {m: f"e4/{m}_{period}" for m in METHODS if (root / f"e4/{m}_{period}").exists()}
        if not runs:
            continue
        x = {m: excess_returns(root, run) for m, run in runs.items()}
        base = next(iter(x.values()))
        yield "5.8", f"{period}: return of cash per year", 100 * annual_return(base.rf), "%"
        yield "5.8", f"{period}: decisions in stress weeks", weekly(root, runs["B1"]).regime.sum(), ""
        beat = sum(np.prod(1 + r.ret) > np.prod(1 + base.rf) for r in x.values())
        yield "5.8", f"{period}: methods that earned more than cash", beat, ""
        yield "5.8", f"{period}: methods with a loss", sum(np.prod(1 + r.ret) < 1 for r in x.values()), ""
        for m, run in runs.items():
            w = weekly(root, run)
            yield "5.8", f"{period}: {m} starts above a limit", 100 * w.breach.mean(), "%"
            yield "5.8", f"{period}: {m} at a limit", 100 * (w.usage_max_target >= AT_LIMIT).mean(), "%"
            yield (
                "5.8",
                f"{period}: {m} starts more than 5% above a limit",
                100 * (w.severity > 0.05).mean(),
                "%",
            )
            held = np.abs(np.load(root / run / "books.npz")["executed"])
            bonds = held[:, [IX[t] for t in RATES_FUT]].sum() / held.sum() if held.any() else 0.0
            yield "5.8", f"{period}: {m}, mean sum of all positions", held.sum(axis=1).mean(), "x"
            yield "5.8", f"{period}: {m}, share of Treasury futures in it", 100 * bonds, "%"
        forced = {m: weekly(root, run).forced_cost.sum() for m, run in runs.items()}
        span = pd.DatetimeIndex(weekly(root, runs["B1"]).date)
        yield (
            "5.8",
            f"{period}: forced sales, largest cost per year of a method",
            1e4 * max(forced.values()) / ((span[-1] - span[0]).days / 365.25),
            "bp",
        )
        w = weekly(root, runs["CC"])
        yield (
            "5.8",
            f"{period}: CC, its own breach event with the realized week",
            100 * w.cc_breach.mean(),
            "%",
        )
        for m, name in itertools.product(("CC", "SP"), ("calm", "stress")):
            e = x[m].excess[x[m].stress == (name == "stress")]
            if len(e) > 2:
                yield "5.8", f"{period}: Sharpe ratio of {m} in {name} weeks", sharpe(e), ""
        for a, b in [("CC", m) for m in METHODS if m != "CC"] + [("SP", "B2")]:
            gap, p = sharpe_difference_test(x[a].excess, x[b].excess)
            yield "5.8", f"{period}: Sharpe ratio of {a} minus {b}", gap, ""
            yield "5.8", f"{period}: Sharpe ratio of {a} minus {b}, p-value", p, ""
        p = np.sort(
            [sharpe_difference_test(x[a].excess, x[b].excess)[1] for a, b in itertools.combinations(x, 2)]
        )
        yield "5.8", f"{period}: pairs of methods", len(p), ""
        yield (
            "5.8",
            f"{period}: smallest p-value of a pair, corrected for the number of pairs",
            (min(1.0, len(p) * p[0])),
            "",
        )
    for m in METHODS:
        if (root / f"e4/{m}_test").exists():
            nav = pd.read_parquet(root / f"e4/{m}_test" / "daily.parquet").nav
            year = nav.groupby(nav.index.year).last().pct_change()
            for y, r in year.dropna().items():
                yield "5.8", f"{m}: return in the calendar year {y}", 100 * r, "%"
            if m in ("CC", "SP") and {2020, 2025} <= set(year.dropna().index):
                rest = year.dropna().drop([2020, 2025])
                yield (
                    "5.8",
                    f"{m}: return over the other years of the test together",
                    (100 * (np.prod(1 + rest) - 1)),
                    "%",
                )
                for y, r in gains(root, f"e4/{m}_test").loc[[2020, 2025]].iterrows():
                    for name in ("treasury futures", "commodities", "gold and silver", "all instruments"):
                        yield "5.8", f"{m}: gain from {name} in {y}, share of NAV", r[name], "%"
    if (root / "e4/SP-MS_test").exists():
        w = weekly(root, "e4/SP-MS_test")
        for y, share in (w.m_ms_cash > 1 - 1e-6).groupby(w.year).mean().items():
            yield (
                "5.8",
                f"SP-MS: weeks of {y} in which the multistage model holds only cash",
                100 * share,
                "%",
            )


def limits_reached(ctx: Context, root: Path) -> Iterator[Row]:
    """Which limits stop the books in validation (the panel of the context ends there)."""
    w = weekly(root, "e4/B1_validation")
    x0 = np.load(root / "e4/B1_validation" / "books.npz")["x0"]
    engine = ctx.engine()
    steps = [b1(engine.week(int(j), nav, x, {}).inputs()) for j, nav, x in zip(w.j, w.nav_t, x0, strict=True)]
    cut = np.array([s.cut for s in steps])
    yield (
        "5.8",
        f"validation: B1, weeks of {len(cut)} in which a limit cuts the whole book",
        (cut > 1).sum(),
        "",
    )
    yield "5.8", "validation: B1, mean factor of the cut", cut.mean(), "x"
    w = weekly(root, "e4/CC_validation")
    rows = [set(str(r).split(",")) for r in w.breach_rows[w.breach]]
    yield "5.8", "validation: CC, weeks that start above a limit", len(rows), ""
    on_bonds = sum(bool(r & TREASURY_ROWS) for r in rows)
    yield "5.8", "validation: CC, of which above the limit on net Treasury exposure", on_bonds, ""
    for m, rows in (("B1", {"capital": 1}), ("SP", {"net Treasury exposure": 3, "capital": 1})):
        share = binding_limits(ctx, root, f"e4/{m}_validation")
        for name, r in rows.items():
            yield "5.8", f"validation: {m} reaches the limit on {name}", 100 * share[r], "%"


SECTIONS = (
    data,
    missed_rolls,
    scenarios,
    sizes,
    chance,
    two_stage,
    risk_aversion,
    algorithms,
    stages,
    draws,
    comparison,
    limits_reached,
    forecast_and_noise,
)


def build(ctx: Context, root: Path = RESULTS, out: Path = OUT) -> pd.DataFrame:
    """Compute every number from the raw results in ``root`` and write them into ``out``."""
    ctx = replace(ctx, settings=chosen_settings(ctx, root))
    rows = [row for section in SECTIONS for row in section(ctx, root)]
    table = pd.DataFrame(rows, columns=["section", "statement", "value", "unit"])
    table["value"] = table.value.astype(float)
    table = table.sort_values("section", kind="stable", ignore_index=True)  # the order of the report
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / NAME, index=False, float_format="%.10g")
    return table


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    numbers = build(load_context())
    print(numbers.to_string(index=False, float_format=lambda v: f"{v:.4g}"))
