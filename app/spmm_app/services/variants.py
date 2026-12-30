"""The 18 backtests that the study ran with other settings, and the rule that chose among them.

Everything is read from the bundle. The rule is applied again here only to show its two steps; a test
compares the choice with the frozen settings, and the numbers with the saved tables of the study.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

import pandas as pd

from ..ports import Results
from . import results as saved
from .words import number, percent, plain

ENOUGH = 0.5  # config.yaml selection.admissible_vol_share: least risk, as a share of that of B1
CASH = "cash"


@dataclass(frozen=True)
class Family:
    symbol: str
    column: str  # of the table of runs
    prefix: str  # of the names of the runs
    suffix: str = ""
    chooses: bool = True  # False: a comparison, from which the study chose nothing
    not_a_candidate: tuple[float, ...] = ()

    def label(self, value: float) -> str:
        said = percent(value, 0) if self.column == "eps" else plain(value)
        return f"{self.symbol} = {said}"


FAMILIES: Mapping[str, Family] = MappingProxyType(  # the name is also the value in the address
    {
        "λ of SP-CVaR": Family("λ", "lam", "lambda/", "/recourse", not_a_candidate=(0.0,)),
        "λ without forced trades": Family("λ", "lam", "lambda/", "/static", chooses=False),
        "λ_mv of B3": Family("λ_mv", "lam_mv", "b3/"),
        "ε of CC": Family("ε", "eps", "cc/"),
    }
)


def runs(results: Results, name: str) -> pd.DataFrame:
    """The backtests of a family, in the order of the setting, with the two steps of the choice."""
    f = FAMILIES[name]
    r = results.table("runs")
    r = r[r.run.str.startswith(f.prefix) & r.run.str.endswith(f.suffix)].sort_values(f.column)
    chosen = float(results.manifest().settings[f.column])
    empty = r.always_empty.astype(bool)
    return pd.DataFrame(
        {
            "run": r.run,
            "setting": [f.label(v) for v in r[f.column]],
            "value": r[f.column],
            "return": r.net_annual_return,
            "volatility": r.volatility,
            "sharpe": r.sharpe.where(~empty),  # an empty book has no ratio and no score
            "max_drawdown": r.max_drawdown,
            "cvar": r.cvar95,
            "turnover": r.turnover,
            "leverage": r.leverage_mean,
            "breach": r.breach_freq,
            "empty": r.empty_share,
            "enough": r.sd_excess >= ENOUGH * _risk_of_b1(results),
            "score": r.S.where(~empty),
            "candidate": [f.chooses and v not in f.not_a_candidate for v in r[f.column]],
            "used": r[f.column] == chosen,
        }
    ).reset_index(drop=True)


def _risk_of_b1(results: Results) -> float:
    return float(saved.final_runs(results, "validation").loc["B1"].sd_excess)


def chosen(table: pd.DataFrame) -> str | None:
    """The setting that the rule picks: the highest score among the candidates with enough risk."""
    left = table[table.candidate & table.enough]
    return None if left.empty else str(left.loc[left.score.idxmax()].setting)


def scored(score: float) -> str:
    """The score S as text. It runs over five powers of ten, on both sides of zero."""
    if pd.isna(score):
        return "–"
    digits, power = f"{score:.1e}".split("e")
    raised = str(int(power)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
    return f"{number(float(digits), 1)}·10{raised}"


def over_time(results: Results, name: str, column: str) -> tuple[pd.DataFrame, list[str]]:
    """``column`` week by week for each run (and cash, for the wealth), and the order of the names."""
    table = runs(results, name)
    v = results.table("variants_weekly")
    names = {r.run: r.setting + (" (chosen)" if r.used else "") for r in table.itertuples()}
    v = v[v.run.isin(names)]
    if column != "wealth":
        data = pd.DataFrame({"date": pd.to_datetime(v.date), "series": v.run.map(names), "value": v[column]})
        return data.reset_index(drop=True), list(names.values())
    start = pd.Timestamp(saved.period_facts(results, "validation")["first_execution"])
    done = v.dropna(subset=["wealth"])
    one = done[done.run == table.run.iloc[0]]
    lines = [(names[run], g.week_end, g.wealth) for run, g in done.groupby("run", sort=False)]
    lines.append((CASH, one.week_end, one.cash_wealth))
    parts = [
        pd.DataFrame({"date": pd.DatetimeIndex([start, *dates]), "series": label, "value": [1.0, *values]})
        for label, dates, values in lines
    ]
    return pd.concat(parts, ignore_index=True), [*names.values(), CASH]
