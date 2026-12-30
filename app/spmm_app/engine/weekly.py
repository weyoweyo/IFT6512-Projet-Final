"""The study's weekly backtest, one week per call, so that a page can show progress, pause and stop.

There is no second weekly loop here. ``spmm.backtest.run`` runs the decisions of a period; for each step
the calendar is relabelled so that the period is a single week, and the state of the week before is
passed on. Week by week this gives what one call over the whole window gives, to the last digit
(``app/tests/test_app_weekly.py``). Costs, margins, fees and the lag of one day are those of the study.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from types import MappingProxyType

import numpy as np
import pandas as pd

from spmm import metrics
from spmm.backtest import BacktestResult, run
from spmm.data.calendar import VALIDATION
from spmm.methods import Engine, make

from ..ports import DecisionDate, Measured, PortError, Run
from .failures import said_plainly
from .history import History

EMPTY = 1e-9  # a book below this gross position holds nothing; the study uses the same number


def only(engine: Engine, first: int, last: int) -> Engine:
    """The same engine, for which the period of validation is the decisions ``first`` to ``last``."""
    cal = engine.market.cal
    number = np.arange(len(cal))
    period = np.where((number >= first) & (number <= last), VALIDATION, "outside the window")
    windowed = copy.copy(engine)
    windowed.market = replace(engine.market, cal=replace(cal, period=period))
    return windowed


class Weekly:
    """Implements :class:`spmm_app.ports.Backtests` on the market history."""

    def __init__(self, history: History) -> None:
        self._history = history

    def weeks(self) -> tuple[DecisionDate, ...]:
        return self._history.dates()

    def step(self, run_so_far: Run) -> Run:
        request, done = run_so_far.request, run_so_far.done
        if run_so_far.finished:
            raise PortError("this backtest has come to its end")
        engine, first = self._engine(request)
        week = first + done
        state = copy.deepcopy(run_so_far.parts[-1].state) if done else None  # the parts are never changed
        with said_plainly():
            part = run(only(engine, week, week), make(request.method), VALIDATION, state=state)
        ends = str(part.daily.index[-1].date())
        start = (str(part.daily.index[0].date()),) if not done else ()
        begin = (float(part.daily.nav.iloc[0]),) if not done else ()
        return Run(
            request,
            (*run_so_far.days, *start, ends),
            (*run_so_far.nav, *begin, float(part.state.nav)),
            (*run_so_far.parts, part),
        )

    def measured(self, run_so_far: Run) -> Measured:
        """The weeks done so far, put together and given to the study's own measures."""
        if run_so_far.done < 2:
            raise PortError("one complete week is needed to measure a backtest")
        engine, first = self._engine(run_so_far.request)
        market = only(engine, first, first + run_so_far.done - 1).market
        whole = joined(run_so_far.parts)
        values = metrics.measures(whole, market, engine.signals)
        returns = metrics.weekly_returns(whole, market.cal, engine.signals)
        weekly = whole.weekly.merge(returns[["j", "ret", "rf", "excess"]], on="j", how="left")
        weekly["empty"] = np.abs(whole.books["target"]).sum(axis=1) < EMPTY
        ends = market.cal.exe_pos[weekly.j.to_numpy() + 1]
        weekly["week_end"] = market.panel.dates[ends]
        weekly.loc[weekly.ret.isna(), "week_end"] = pd.NaT
        return Measured(MappingProxyType(values), weekly.drop(columns="j"))

    def difference(self, one: Measured, other: Measured) -> tuple[float, float]:
        a, b = (m.weekly.excess.dropna().to_numpy() for m in (one, other))
        if len(a) != len(b):
            raise PortError("two backtests are compared on the same weeks only")
        return metrics.sharpe_difference_test(a, b)

    def above_luck(self, run_so_far: Measured, trials: int, weekly_variance: float) -> float:
        excess = run_so_far.weekly.excess.dropna().to_numpy()
        return metrics.deflated_sharpe(excess, trials, weekly_variance)

    def _engine(self, request) -> tuple[Engine, int]:
        engine, first = self._history.engine(request, request.nav or self._history.fund_nav)
        if first + request.weeks - 1 > self._history.last:
            raise PortError(f"{request.weeks} weeks from {request.date} go beyond the validation years")
        return engine, first


def joined(parts: tuple[BacktestResult, ...]) -> BacktestResult:
    """Weekly results in a row as one result. Each part starts on the day on which the last one ended."""
    daily = [p.daily if k == 0 else p.daily.iloc[1:] for k, p in enumerate(parts)]
    contrib = [p.contrib if k == 0 else p.contrib[1:] for k, p in enumerate(parts)]
    return replace(
        parts[-1],
        daily=pd.concat(daily),
        contrib=np.concatenate(contrib),
        weekly=pd.concat([p.weekly for p in parts], ignore_index=True),
        books={name: np.concatenate([p.books[name] for p in parts]) for name in parts[0].books},
    )
