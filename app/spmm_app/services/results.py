"""What the results pages show, as tidy tables made from the bundle.

The measures are the study's own and are read, not recomputed. This module selects, renames and
adds up; where it computes something (a rolling mean, a share of weeks), the name says so.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
import pandas as pd

from ..content.methods import METHODS, NAMES
from ..ports import Results
from . import statistics as stat

CASH = "cash"
COST_PARTS = {
    "cost_spread_fee_bp": "spread and fees",
    "cost_impact_bp": "market impact",
    "cost_roll_bp": "futures rolls",
    "cost_short_fee_bp": "short-sale fee",
}
LEVERAGE_LIMIT = 4.0  # config.yaml limits.leverage; a test compares the two
CAPITAL_LIMIT = 0.9  # 1 - limits.c_min
ALMOST_CASH = 0.1  # leverage under which a book is called almost empty: 1/40 of the limit


def period_facts(results: Results, period: str) -> dict:
    return results.facts("periods")["periods"][period]


def final_runs(results: Results, period: str, methods: Sequence[str] = METHODS) -> pd.DataFrame:
    runs = results.table("runs")
    runs = runs[(runs.family == "final") & (runs.period == period)].set_index("method")
    return runs.loc[[m for m in METHODS if m in methods]]


def weekly(results: Results, period: str, methods: Sequence[str] = METHODS) -> pd.DataFrame:
    w = results.table("weekly")
    return w[(w.period == period) & w.method.isin(methods)].reset_index(drop=True)


# ------------------------------------------------------------------------------ scoreboard
def scoreboard(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    runs = final_runs(results, period, methods)
    s = results.table("sharpe")
    s = s[s.period == period].set_index("method").loc[runs.index]
    cash = period_facts(results, period)["cash_annual_return"]
    return pd.DataFrame(
        {
            "method": runs.index,
            "name": [NAMES[m] for m in runs.index],
            "return": runs.net_annual_return,
            "excess": runs.net_annual_return - cash,
            "sharpe": runs.sharpe,
            "low": s.low,
            "high": s.high,
            "volatility": runs.volatility,
            "max_drawdown": runs.max_drawdown,
            "cvar95": runs.cvar95,
            "turnover": runs.turnover,
            "costs": runs[list(COST_PARTS)].sum(axis=1) / 1e4,
            "leverage": runs.leverage_mean,
            "breach": runs.breach_freq,
            "almost_cash": weeks_almost_in_cash(results, period, methods),
        }
    ).reset_index(drop=True)


def weeks_almost_in_cash(results: Results, period: str, methods: Sequence[str] = METHODS) -> pd.Series:
    """Share of the weeks with a leverage below ``ALMOST_CASH``, weeks without any position included."""
    w = weekly(results, period, methods)
    share = (w.leverage < ALMOST_CASH).groupby(w.method).mean()
    return share.loc[[m for m in METHODS if m in methods]]


def sharpe_dots(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    s = results.table("sharpe")
    s = s[(s.period == period) & s.method.isin(methods)]
    return s.rename(columns={"sharpe": "value"})[["method", "value", "low", "high"]].reset_index(drop=True)


def ratios_away_from_zero(results: Results) -> list[tuple[str, str, float, float]]:
    """(method, period, low, high) of every final run whose 95% interval does not hold zero."""
    s = results.table("sharpe")
    away = s[(s.low > 0) | (s.high < 0)]
    return [(r.method, r.period, r.low, r.high) for r in away.itertuples()]


# ------------------------------------------------------------------------------ performance
def wealth(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    """Value of one dollar at the end of each complete week, and the same dollar in Treasury bills."""
    w = weekly(results, period, methods)
    start = pd.Timestamp(period_facts(results, period)["first_execution"])
    parts = []
    for method, g in w.groupby("method"):
        g = g.dropna(subset=["wealth"])
        parts.append(_series(method, [start, *g.week_end], [1.0, *g.wealth]))
    one = w[w.method == w.method.iloc[0]].dropna(subset=["wealth"])
    parts.append(_series(CASH, [start, *one.week_end], [1.0, *one.cash_wealth]))
    return pd.concat(parts, ignore_index=True)


def drawdown(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    w = weekly(results, period, methods).dropna(subset=["drawdown"])
    return pd.DataFrame({"date": w.week_end, "method": w.method, "value": -w.drawdown})


def _series(method: str, dates, values) -> pd.DataFrame:
    return pd.DataFrame({"date": pd.DatetimeIndex(dates), "method": method, "value": values})


def stress_bands(results: Results, period: str) -> pd.DataFrame:
    """Runs of consecutive stress weeks (VIX of 25 or more on the decision day)."""
    w = weekly(results, period, METHODS[:1])
    rows, open_ = [], None
    ends = [*w.exe_date.iloc[1:], pd.Timestamp(period_facts(results, period)["last_day"])]
    for stress, start, end in zip(w.regime == 1, w.exe_date, ends, strict=True):
        if stress and open_ is None:
            open_ = [start, end]
        elif stress:
            open_[1] = end
        elif open_ is not None:
            rows.append(open_)
            open_ = None
    if open_ is not None:
        rows.append(open_)
    return pd.DataFrame(rows, columns=["start", "end"])


def yearly(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    y = results.table("years")
    y = y[(y.period == period) & y.method.isin(methods)]
    cash = y.drop_duplicates("year").assign(method=CASH, ret=lambda d: d.cash)
    out = pd.concat([y, cash], ignore_index=True)
    return pd.DataFrame({"year": out.year.astype(str), "method": out.method, "value": out.ret})


def by_market_state(results: Results, period: str, methods: Sequence[str], stress: bool) -> pd.DataFrame:
    """Mean weekly excess return in calm or in stress weeks, in basis points, with its 95% interval."""
    w = weekly(results, period, methods).dropna(subset=["excess"])
    w = w[w.regime == int(stress)]
    rows = []
    for method in [m for m in METHODS if m in methods]:
        e = 1e4 * w[w.method == method].excess.to_numpy()
        half = stat.t95(len(e)) * e.std(ddof=1) / math.sqrt(len(e))
        rows.append((method, e.mean(), e.mean() - half, e.mean() + half, len(e)))
    return pd.DataFrame(rows, columns=["method", "value", "low", "high", "weeks"])


def weekly_returns(results: Results, period: str, method: str) -> pd.Series:
    return weekly(results, period, [method]).ret.dropna().reset_index(drop=True)


def sample_var(returns: np.ndarray, level: float = 0.95) -> tuple[float, int]:
    """The loss that ``level`` of the weeks do not exceed, and the number of weeks in the tail.

    The smallest loss whose share of the sample reaches the level, as ``spmm.scenarios.weighted_var``.
    """
    losses = np.sort(-np.asarray(returns, float))
    k = math.ceil(level * len(losses) - 1e-9) - 1
    return float(losses[k]), math.ceil((1 - level) * len(losses) - 1e-9)


# ------------------------------------------------------------------------------ costs and trading
def cost_parts(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    runs = final_runs(results, period, methods)
    out = runs[list(COST_PARTS)].rename(columns=COST_PARTS).assign(total=lambda d: d.sum(axis=1))
    return out.reset_index().melt("method", var_name="part", value_name="value")


def bridge(results: Results, period: str, method: str) -> pd.DataFrame:
    """From gross to net gain, in basis points of the mean NAV per year (the unit of the measures)."""
    d = results.table("daily")
    d = d[(d.period == period) & (d.method == method)]
    run = final_runs(results, period, [method]).iloc[0]
    unit = 1e4 / d.nav.mean() / (run.weeks / stat.WEEKS_PER_YEAR)
    rows = [
        ("interest on cash", unit * d.rf_pnl.sum(), "change"),
        ("gain of the positions", unit * d.pos_pnl.sum(), "change"),
    ]
    rows.append(("gross gain", rows[0][1] + rows[1][1], "total"))
    rows += [(name, -run[column], "change") for column, name in COST_PARTS.items()]
    rows.append(("net gain", unit * (d.nav.iloc[-1] - d.nav.iloc[0]), "total"))
    return pd.DataFrame(rows, columns=["step", "value", "kind"])


def rolling_turnover(results: Results, period: str, methods: Sequence[str], weeks: int = 13) -> pd.DataFrame:
    w = weekly(results, period, methods)
    mean = w.groupby("method").turnover.transform(lambda s: s.rolling(weeks).mean())
    return pd.DataFrame({"date": w.exe_date, "method": w.method, "value": mean}).dropna()


def cumulative_cost(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    """All costs paid since the start, each day as a share of that day's NAV."""
    d = results.table("daily")
    d = d[(d.period == period) & d.method.isin(methods)]
    paid = d[["short_fee", "roll_cost", "trade_spread_fee", "trade_impact"]].sum(axis=1) / d.nav
    total = paid.groupby(d.method).cumsum()
    out = pd.DataFrame({"date": d.date, "method": d.method, "value": total})
    return out[out.groupby("method").cumcount() % 5 == 0].reset_index(drop=True)  # one day in five


# ------------------------------------------------------------------------------ risk and limits
def over_time(results: Results, period: str, methods: Sequence[str], column: str) -> pd.DataFrame:
    w = weekly(results, period, methods)
    return pd.DataFrame({"date": w.exe_date, "method": w.method, "value": w[column]})


def rolling_volatility(
    results: Results, period: str, methods: Sequence[str], weeks: int = 52
) -> pd.DataFrame:
    w = weekly(results, period, methods).dropna(subset=["ret"])
    sd = w.groupby("method").ret.transform(lambda s: s.rolling(weeks).std(ddof=1))
    value = math.sqrt(stat.WEEKS_PER_YEAR) * sd
    return pd.DataFrame({"date": w.week_end, "method": w.method, "value": value}).dropna()


def weeks_above_a_limit(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    runs = final_runs(results, period, methods)
    w = weekly(results, period, methods)
    large = (w.severity > 0.05).groupby(w.method).mean()
    return pd.DataFrame(
        {
            "method": runs.index,
            "value": 100 * runs.breach_freq.to_numpy(),
            "more_than_5pct_above": 100 * large.loc[runs.index].to_numpy(),
            "mean_excess": 100 * runs.breach_sev_mean.to_numpy(),
            "largest_excess": 100 * runs.breach_sev_max.to_numpy(),
            "weeks_with_forced_trades": runs.forced_weeks.astype(int).to_numpy(),
            "forced_cost_bp_per_year": (runs.forced_cost_bp / (runs.weeks / stat.WEEKS_PER_YEAR)).to_numpy(),
        }
    )


def limits_broken(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    """Share of the weeks that start above each limit (in %); only the limits that are broken at all."""
    names = results.facts("universe")["limits"]
    w = weekly(results, period, methods)
    rows = []
    for method, g in w.groupby("method"):
        broken = g.breach_rows[g.breach_rows != ""].str.split(",").explode().astype(int)
        share = 100 * broken.value_counts() / len(g)
        rows += [(names[i], method, float(share.get(i, 0.0))) for i in range(len(names))]
    out = pd.DataFrame(rows, columns=["limit", "method", "value"])
    ever = out.groupby("limit").value.max()
    return out[out.limit.isin(ever[ever > 0].index)].reset_index(drop=True)


def var_check(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    """Share of weeks whose loss is above the 95% VaR predicted at the decision (5% if well calibrated)."""
    runs = final_runs(results, period, methods).dropna(subset=["var_exceed_share"])
    return pd.DataFrame({"method": runs.index, "value": 100 * runs.var_exceed_share.to_numpy()})


def losses_and_var(results: Results, period: str, method: str) -> pd.DataFrame:
    w = weekly(results, period, [method]).dropna(subset=["excess", "m_var_pred"])
    out = pd.DataFrame({"date": w.date, "loss": -w.excess, "var": w.m_var_pred})
    return out.assign(exceeds=out.loss > out["var"]).reset_index(drop=True)


def modelled_breach(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    """Share of weeks with a breach when the realized week replaces the scenarios of CC (spec 14 §6)."""
    runs = final_runs(results, period, methods)
    return pd.DataFrame({"method": runs.index, "value": 100 * runs.cc_breach_rate.to_numpy()})
