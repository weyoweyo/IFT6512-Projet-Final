"""The backtest lab: what a visitor asks for, as requests; what the runs gave, as tables.

No week is run here and no measure is computed twice: the measures are the study's own. This module adds
the reference (the same method, on the same weeks, with the settings of the study), how sure a number
is, and how many settings have been tried before it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..content import setup
from ..ports import CASH, BacktestRequest, Backtests, DecisionDate, Measured, PortError, Results, Run
from . import lab
from . import results as saved
from . import statistics as stat
from .session import Ledger
from .words import number

YOURS, STUDYS = "yours", "the study's"  # settings
FORECAST = ("theta", "sleeve_weights")  # not read by B1
ONE_YEAR = 52  # weeks: a Sharpe ratio is shown for a longer window only
SURE = 0.95  # a deflated Sharpe ratio below this level does not rule luck out


@dataclass(frozen=True)
class Plan:
    """The form as it was when the visitor pressed Run."""

    date: str
    weeks: int
    methods: tuple[str, ...]  # in the fixed order
    nav: float | None
    changes: Mapping[str, object] = field(default_factory=dict)  # only what differs from the study
    form_b: bool = False  # in a browser CC runs with Form B, and its reference too

    def request(self, method: str) -> BacktestRequest:
        """With the settings of the visitor: those that this method reads."""
        used = (*lab.FUND, *lab.OWN[method])
        changes = {k: v for k, v in self.changes.items() if k in used}
        if method == "B1":  # it uses no forecast
            changes = {k: v for k, v in changes.items() if k not in FORECAST}
        changes |= self._form(method, changes)
        return BacktestRequest.of(self.date, self.weeks, method, self.nav, **changes)

    def reference(self, method: str) -> BacktestRequest:
        """The same weeks with the settings of the study."""
        return BacktestRequest.of(self.date, self.weeks, method, **self._form(method, {}))

    def _form(self, method: str, changes: Mapping) -> dict[str, str]:
        return {"cc_form": "B"} if self.form_b and method == "CC" and "cc_form" not in changes else {}

    @property
    def own(self) -> tuple[BacktestRequest, ...]:
        """The settings that the visitor tries: those that differ from the reference."""
        return tuple(self.request(m) for m in self.methods if self.request(m) != self.reference(m))

    @property
    def unused(self) -> list[str]:
        """Changed settings that none of the chosen methods reads."""
        read = {name for m in self.methods for name, _ in self.request(m).changes}
        return [k for k in self.changes if k not in read]

    @property
    def requests(self) -> tuple[BacktestRequest, ...]:
        """Everything to run: each method, then its reference."""
        return tuple(r for m in self.methods for r in (self.request(m), self.reference(m)))


def plan(
    results: Results,
    weeks: Sequence[DecisionDate],
    months: tuple[str, str],
    methods: Sequence[str],
    nav: float | None,
    values: Mapping[str, object],
    in_browser: bool,
) -> Plan:
    first, count = window(weeks, *months)
    nav = None if nav == setup.value("nav") else nav  # the size of the study, chosen by its number
    chosen = lab.choose(results, first, methods, CASH, nav, values)
    return Plan(first, count, chosen.methods, nav, chosen.changes, in_browser)


def months(weeks: Sequence[DecisionDate]) -> list[str]:
    return list(dict.fromkeys(w.date[:7] for w in weeks))


def window(weeks: Sequence[DecisionDate], first: str, last: str) -> tuple[str, int]:
    """The decisions from the month ``first`` to the month ``last`` (YYYY-MM), both included."""
    days = [w.date for w in weeks if first <= w.date[:7] <= last]
    if not days:
        raise PortError(f"no decision lies between {first} and {last}")
    return days[0], len(days)


# ------------------------------------------------------------------------------ how much of it is luck
@dataclass(frozen=True)
class Luck:
    """What it means that a setting was not the first one to be tried."""

    trial: int  # its number in this session
    here: int  # settings tried in this session so far
    study: int  # backtests that the study logged
    by_luck: float  # Sharpe ratio that the highest of so many settings without skill would reach
    if_unrelated: float  # the same, if the settings had nothing in common
    deflated: float  # how surely the ratio lies above it: 1 minus a p-value

    @property
    def tried(self) -> int:
        return self.here + self.study

    @property
    def excluded(self) -> bool:
        return self.deflated >= SURE


# ------------------------------------------------------------------------------ what came out
@dataclass(frozen=True, eq=False)
class Outcome:
    """A method after its job: with the visitor's settings, and with those of the study."""

    method: str
    yours: Measured | None  # None when no setting that the method reads was changed
    study: Measured
    difference: float | None = None  # of the two Sharpe ratios, yours minus the study's
    p: float | None = None
    luck: Luck | None = None  # for the visitor's settings, where a ratio is shown

    @property
    def shown(self) -> dict[str, Measured]:
        return {STUDYS: self.study} if self.yours is None else {YOURS: self.yours, STUDYS: self.study}


def complete_weeks(m: Measured) -> int:
    return int(m.weekly.ret.notna().sum())


def excess(m: Measured) -> np.ndarray:
    return m.weekly.excess.dropna().to_numpy()


def always_empty(m: Measured) -> bool:
    """The fund stayed in cash: its return over cash is rounding noise, and has no ratio."""
    return bool(m.weekly["empty"].all())


def ratio(m: Measured) -> stat.SharpeEstimate | None:
    """The Sharpe ratio with its interval; None where it would mean nothing."""
    if complete_weeks(m) <= ONE_YEAR or always_empty(m):
        return None
    return stat.sharpe_estimate(excess(m))


def summary(outcomes: Sequence[Outcome]) -> pd.DataFrame:
    """One row per method and settings. Return, costs and turnover are per year, or over the whole window
    when it is too short to speak of a year."""
    rows = []
    for o in outcomes:
        for name, m in o.shown.items():
            v, sharpe = m.measures, ratio(m)
            short, years = complete_weeks(m) <= ONE_YEAR, complete_weeks(m) / stat.WEEKS_PER_YEAR
            part = years if short else 1.0
            net = float(_wealth(m).value.iloc[-1] - 1) if short else v["net_annual_return"]
            costs = part * sum(v[c] for c in saved.COST_PARTS) / 1e4
            fall = largest_fall(m)
            rows.append(
                {
                    "method": o.method,
                    "settings": name,
                    "return": net,
                    "costs": costs,
                    "gross": net + costs,
                    "volatility": v["volatility"],
                    "sharpe": sharpe.sharpe if sharpe else np.nan,
                    "interval": f"{number(sharpe.low, 2)} to {number(sharpe.high, 2)}" if sharpe else None,
                    "t": sharpe.t if sharpe else np.nan,
                    "max_drawdown": v["max_drawdown"],
                    "fall": f"{fall[0]:%b %Y} to {fall[1]:%b %Y}" if fall else None,
                    "worst_week": v["worst_week"],
                    "worst_end": m.weekly.loc[m.weekly.ret.idxmin(), "week_end"],
                    "turnover": part * v["turnover"],
                    "leverage": v["leverage_mean"],
                    "breach": v["breach_freq"],
                    "empty": v["empty_share"],
                }
            )
    return pd.DataFrame(rows)


def largest_fall(m: Measured) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """From the peak to the lowest point after it; None when the value never fell."""
    line = _wealth(m)
    below = line.value / line.value.cummax() - 1
    if below.min() >= 0:
        return None
    low = int(below.idxmin())
    return line.date[int(line.value[: low + 1].idxmax())], line.date[low]


def _wealth(m: Measured, column: str = "ret") -> pd.DataFrame:
    """One dollar at the first execution, at the end of each complete week."""
    done = m.weekly.dropna(subset=["ret"])
    dates = pd.DatetimeIndex([m.weekly.exe_date.iloc[0], *done.week_end])
    return pd.DataFrame({"date": dates, "value": np.r_[1.0, np.cumprod(1 + done[column].to_numpy())]})


def over_time(outcome: Outcome, what: str) -> tuple[pd.DataFrame, list[str]]:
    """``what``: wealth, drawdown or leverage. Long table with date, series, value; the order of the names."""
    parts = []
    for name, m in outcome.shown.items():
        if what == "leverage":
            line = pd.DataFrame({"date": pd.DatetimeIndex(m.weekly.exe_date), "value": m.weekly.leverage})
        else:
            line = _wealth(m)
            if what == "drawdown":
                line["value"] = line.value / line.value.cummax() - 1
        parts.append(line.assign(series=name))
    if what == "wealth":
        parts.append(_wealth(outcome.study, "rf").assign(series=CASH))
    data = pd.concat(parts, ignore_index=True)
    return data, list(dict.fromkeys(data.series))


def so_far(runs: Sequence[Run]) -> pd.DataFrame:
    """Value of one dollar in every run of a job that is not over: date, method, value."""
    parts = [
        pd.DataFrame(
            {
                "date": pd.DatetimeIndex(r.days),
                "method": r.request.method,
                "value": np.array(r.nav) / r.nav[0],
            }
        )
        for r in runs
        if r.done
    ]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["date", "method", "value"])


# ------------------------------------------------------------------------------ the saved run
def gap_to_the_saved_run(results: Results, request: BacktestRequest, found: Measured) -> float | None:
    """Largest difference of a weekly return with the run that the study saved.

    Only a run with the settings of the study that starts on the first week can be compared: a later
    start finds the fund in cash, where the saved run already holds a book. A week that the saved run
    does not have is an infinite difference: something is wrong, and it must not pass unseen.
    """
    if not request.as_in_the_study:
        return None
    kept = saved.weekly(results, "validation", [request.method])
    if str(pd.Timestamp(kept.date.iloc[0]).date()) != request.date:
        return None
    ours = found.weekly.dropna(subset=["ret"]).set_index("date").ret
    gaps = (ours - kept.set_index("date").ret.reindex(ours.index)).abs()
    return float("inf") if gaps.empty or gaps.isna().any() else float(gaps.max())


# ------------------------------------------------------------------------------ the comparison
def outcome(
    results: Results,
    loop: Backtests,
    ledger: Ledger,
    study: Measured,
    request: BacktestRequest,
    yours: Measured | None,
) -> Outcome:
    """A method beside its reference, and beside everything that was tried before.

    ``yours`` is None when the visitor changed nothing that the method reads. The study logged its
    backtests; how far their weekly Sharpe ratios spread is the variance that the deflated ratio needs.
    """
    if yours is None or ratio(yours) is None or ratio(study) is None:
        return Outcome(request.method, yours, study)
    difference, p = loop.difference(yours, study)
    logged, weeks = results.facts("ledger"), complete_weeks(yours)
    here, before = len(ledger.tried), int(logged["trials"])
    # the ratios of a shorter window spread more, in proportion to one over the square root of its weeks
    whole = saved.period_facts(results, "validation")["complete_weeks"]
    variance = float(logged["weekly_sharpe_variance"]) * whole / weeks
    luck = Luck(
        trial=ledger.number(request),
        here=here,
        study=before,
        by_luck=stat.best_sharpe_by_luck(here + before, variance),
        if_unrelated=stat.best_sharpe_by_luck(here + before, 1 / weeks),
        deflated=loop.above_luck(yours, here + before, variance),
    )
    return Outcome(request.method, yours, study, difference, p, luck)
