"""How much of the ranking is luck: two periods, 21 pairs, five draws, and the number of trials."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd

from ..content.methods import METHODS
from ..ports import Results
from . import results as saved
from . import statistics as stat

PERIODS = {"validation": "validation, 2013–2019", "test": "test, 2020–2026"}
DRAWS = ("four other draws", "draw used in the study")
HOLDS, AWAY = "zero is inside the interval", "zero is outside, before the correction"


def change_of_order(results: Results, methods: Sequence[str] = METHODS) -> pd.DataFrame:
    s = results.table("sharpe").rename(columns={"sharpe": "value"})
    s["kind"] = s.period.map(PERIODS)
    order = [m for m in METHODS if m in methods]
    s = s[s.method.isin(order)].sort_values("method", key=lambda c: c.map(METHODS.index), kind="stable")
    return s[["method", "kind", "value"]].reset_index(drop=True)


def ranks(results: Results, period: str) -> pd.Series:
    """1 for the highest Sharpe ratio of the period."""
    s = results.table("sharpe")
    return s[s.period == period].set_index("method").sharpe.rank(ascending=False).astype(int)


def estimates(results: Results, period: str, methods: Sequence[str]) -> pd.DataFrame:
    s = results.table("sharpe")
    s = s[s.period == period].set_index("method").loc[[m for m in METHODS if m in methods]]
    out = s[["sharpe", "se", "low", "high", "t", "skewness", "kurtosis"]]
    if period == "validation":
        out = out.assign(above_luck=s.deflated)
    return out.reset_index()


def pairs(results: Results, period: str, methods: Sequence[str] = METHODS) -> pd.DataFrame:
    """The differences of Sharpe ratios, each written as "better − worse", smallest p-value first.

    The correction is always for the 21 pairs of the study, whatever the filter.
    """
    d = results.table("pairs")
    d = d[(d.period == period) & d["first"].isin(methods) & d["second"].isin(methods)]
    rows = []
    for r in d.itertuples():
        better, worse = (r.first, r.second) if r.difference >= 0 else (r.second, r.first)
        value = abs(r.difference)
        low, high = value - stat.Z95 * r.se, value + stat.Z95 * r.se
        kind = AWAY if low > 0 else HOLDS
        rows.append((f"{better} − {worse}", value, low, high, kind, r.p, r.p_corrected))
    out = pd.DataFrame(rows, columns=["row", "value", "low", "high", "kind", "p", "p_corrected"])
    return out.sort_values("p", kind="stable").reset_index(drop=True)


def draws(results: Results, methods: Sequence[str] = METHODS) -> pd.DataFrame:
    """Validation Sharpe ratio of the methods that use random numbers, for each of the five draws."""
    d = results.table("exp_draws")
    order = [m for m in METHODS if m in methods and m in set(d.method)]
    d = d[d.method.isin(order)].sort_values("method", key=lambda c: c.map(METHODS.index), kind="stable")
    kind = [DRAWS[int(k == 0)] for k in d.draw]
    return pd.DataFrame({"method": d.method, "kind": kind, "value": d.sharpe}).reset_index(drop=True)


def draw_ranges(results: Results) -> pd.DataFrame:
    """Lowest and highest Sharpe ratio over the five draws, per method."""
    return draws(results).groupby("method").value.agg(low="min", high="max")


def luck(results: Results) -> dict:
    """What a search over that many settings would find without any skill."""
    ledger = results.facts("ledger")
    runs = saved.final_runs(results, "validation")
    return {
        "logged": ledger["backtests_logged"],
        "trials": ledger["trials"],
        "by_luck": ledger["best_sharpe_by_luck"],
        "settings_with_a_book": ledger["settings_with_a_book"],
        "best": float(runs.sharpe.max()),
        "best_method": str(runs.sharpe.idxmax()),
        "false_alarm": stat.share_with_a_false_alarm(21),
    }
