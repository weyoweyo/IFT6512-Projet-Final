"""Where a result came from: gains by asset class and by sleeve, the books, the advice of the trees.

Gains are price gains before costs. Each day's gain is a share of the NAV of the day before; the
shares are added up, so a gain here is not compounded.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from ..content.methods import METHODS
from ..ports import Results
from . import results as saved
from .statistics import WEEKS_PER_YEAR

SLEEVES = ("BETA", "TREND", "CARRY", "COUNTRY", "SECTOR")  # order of the models: m_ms_a0 to m_ms_a4
REST = "unexplained"
TOTAL = "total"
BLOCK = 4  # weeks in one column of the map of the book


def classes(results: Results) -> tuple[str, ...]:
    return tuple(results.facts("universe")["groups"])


def tickers(results: Results) -> list[str]:
    return [i["ticker"] for i in results.facts("universe")["instruments"]]


def gains(results: Results, period: str, methods: Sequence[str], kind: str) -> pd.DataFrame:
    """Mean gain per year by asset class (``kind`` = asset) or by sleeve, and their total."""
    runs = saved.final_runs(results, period, methods)
    names = classes(results) if kind == "asset" else (*SLEEVES, REST)
    out = runs[[f"{kind}_{n}" for n in names]].set_axis(names, axis=1)
    out = out.div(runs.weeks / WEEKS_PER_YEAR, axis=0).assign(**{TOTAL: lambda d: d.sum(axis=1)})
    return out.reset_index(names="method").melt("method", var_name="part", value_name="value")


def gains_by_year(results: Results, period: str, method: str, kind: str) -> pd.DataFrame:
    """Gain of one method per calendar year. By sleeve it exists for the validation years only."""
    a = results.table("attribution")
    first = pd.Timestamp(saved.period_facts(results, period)["first_execution"]).year
    # the account of the test opens on 31 December 2019, a day without any position
    a = a[(a.period == period) & (a.method == method) & (a.kind == kind) & (a.year >= first)]
    out = pd.DataFrame({"part": a.name, "year": a.year.astype(str), "value": a.gain})
    total = out.groupby("year", as_index=False).value.sum().assign(part=TOTAL)
    return pd.concat([out, total], ignore_index=True)


def instruments(results: Results, period: str, method: str) -> pd.DataFrame:
    """Total gain of each instrument that was held, its mean position and how often it was held."""
    d = results.table("instruments")
    d = d[(d.period == period) & (d.method == method) & (d.share_of_weeks_held > 0)]
    group = {i["ticker"]: i["group"] for i in results.facts("universe")["instruments"]}
    return pd.DataFrame(
        {
            "ticker": d.ticker,
            "value": d.gain,
            "asset class": d.ticker.map(group),
            "mean absolute position": d.mean_abs_position,
            "share of weeks held": d.share_of_weeks_held,
        }
    ).reset_index(drop=True)


# ------------------------------------------------------------------------------ the book over time
def _book(results: Results, period: str, method: str) -> tuple[pd.DatetimeIndex, np.ndarray]:
    dates = saved.weekly(results, period, [method]).exe_date
    return pd.DatetimeIndex(dates), results.arrays("books")[f"{method}_{period}_executed"].astype(float)


def exposure(results: Results, period: str, method: str) -> pd.DataFrame:
    """Sum of the long and sum of the short positions of each asset class, in multiples of the NAV."""
    dates, book = _book(results, period, method)
    members = np.array([i["group"] for i in results.facts("universe")["instruments"]])
    parts = []
    for name in classes(results):
        inside = book[:, members == name]
        for side in (np.clip(inside, 0, None), np.clip(inside, None, 0)):
            parts.append(pd.DataFrame({"date": dates, "series": name, "value": side.sum(axis=1)}))
    return pd.concat(parts, ignore_index=True)


def book_blocks(results: Results, period: str, method: str) -> pd.DataFrame:
    """The mean position of every instrument over blocks of ``BLOCK`` weeks."""
    dates, book = _book(results, period, method)
    end = pd.Timestamp(saved.period_facts(results, period)["last_day"])
    names, parts = tickers(results), []
    for k in range(0, len(dates), BLOCK):
        stop = dates[k + BLOCK] if k + BLOCK < len(dates) else end
        mean = book[k : k + BLOCK].mean(axis=0)
        parts.append(pd.DataFrame({"date": dates[k], "end": stop, "ticker": names, "value": mean}))
    return pd.concat(parts, ignore_index=True)


def largest_exposure(results: Results, period: str) -> pd.Series:
    """Per method, the mean over the weeks of the sum of all absolute positions (multiples of NAV)."""
    return pd.Series({m: float(np.abs(_book(results, period, m)[1]).sum(axis=1).mean()) for m in METHODS})


# ------------------------------------------------------------------------------ the advice of the trees
def advice(results: Results, period: str) -> pd.DataFrame:
    """SP-MS: the leverage that the tree of each week allows, and the leverage the book then has."""
    w = saved.weekly(results, period, ["SP-MS"])
    cap = pd.DataFrame({"date": w.exe_date, "series": "cap advised by the tree", "value": w.m_leverage_cap})
    book = pd.DataFrame({"date": w.exe_date, "series": "leverage of the book", "value": w.leverage})
    return pd.concat([cap, book], ignore_index=True)


def allocation(results: Results, period: str) -> pd.DataFrame:
    """SP-MS: the first decision of the tree of each week, wealth put in each sleeve (multiples of NAV)."""
    w = saved.weekly(results, period, ["SP-MS"])
    out = w[[f"m_ms_a{k}" for k in range(5)]].set_axis(SLEEVES, axis=1).assign(date=w.exe_date)
    return out.melt("date", var_name="series", value_name="value")


def weeks_all_in_cash(results: Results, period: str) -> float:
    """Share of the weeks in which the tree advises to hold cash only."""
    w = saved.weekly(results, period, ["SP-MS"])
    return float((w[[f"m_ms_a{k}" for k in range(5)]].abs().sum(axis=1) < 1e-6).mean())
