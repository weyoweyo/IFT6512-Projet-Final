"""The backtest lab against the study: one week per call gives the study's own backtest.

Everything here needs ``data/processed``, so it runs on the author's machine and is skipped in CI. No
new setting is tried on a long window: full windows repeat saved runs of the study, others are short.
"""

from __future__ import annotations

import copy
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from lab import RESULTS

from spmm_app.content.methods import METHODS
from spmm_app.engine import EngineAdapter
from spmm_app.ports import LAST_DAY, BacktestRequest, Measured, PortError, Run

pytestmark = pytest.mark.data
REPO = Path(__file__).resolve().parents[2]
FIRST, WHOLE = "2013-01-02", 365
SAVED = REPO / "results" / "e4"


@pytest.fixture(scope="module")
def loop():
    return EngineAdapter(store=RESULTS).backtests()


def run(loop, request: BacktestRequest) -> Run:
    out = Run(request)
    while not out.finished:
        out = loop.step(out)
    return out


@pytest.fixture(scope="module")
def whole(loop):
    """The five fast methods over the seven years, with the settings of the study."""
    return {m: run(loop, BacktestRequest(FIRST, WHOLE, m)) for m in ("B1", "B2", "B3", "SP", "SP-CVaR")}


# ------------------------------------------------------------------------------ the same loop
@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("date", [FIRST, "2015-08-26"])
def test_week_by_week_is_one_call_of_the_study(loop, method: str, date: str) -> None:
    from spmm import backtest
    from spmm.data.calendar import VALIDATION
    from spmm.methods import make
    from spmm_app.engine.weekly import joined, only

    weeks = 6 if method == "CC" else 12
    request = BacktestRequest(date, weeks, method)
    steps = run(loop, request)
    engine, first = loop._engine(request)
    once = backtest.run(only(engine, first, first + weeks - 1), make(method), VALIDATION)
    ours = joined(steps.parts)
    timed = [c for c in once.weekly if c.endswith("time")]
    pd.testing.assert_frame_equal(ours.daily, once.daily, check_exact=True)
    pd.testing.assert_frame_equal(
        ours.weekly.drop(columns=timed), once.weekly.drop(columns=timed), check_exact=True
    )
    assert np.array_equal(ours.contrib, once.contrib)
    for name, book in once.books.items():
        assert np.array_equal(ours.books[name], book), name
    assert asdict(ours.state)["method_state"] == once.state.method_state
    assert np.array_equal(ours.state.N, once.state.N) and ours.state.nav == once.state.nav


@pytest.mark.parametrize("method", ["B1", "B2", "B3", "SP", "SP-CVaR"])
def test_the_whole_period_is_the_saved_run_to_the_cent(whole, method: str) -> None:
    saved = pd.read_parquet(SAVED / f"{method}_validation" / "daily.parquet")
    found = whole[method]
    at = saved.nav.loc[pd.DatetimeIndex(found.days)].to_numpy()
    assert found.days[-1] == LAST_DAY == str(saved.index[-1].date())
    assert np.abs(np.array(found.nav) - at).max() < 0.01


@pytest.mark.parametrize("method", ["CC", "SP-MS"])
def test_a_year_of_the_slow_methods_is_the_saved_run_to_the_cent(loop, method: str) -> None:
    saved = pd.read_parquet(SAVED / f"{method}_validation" / "daily.parquet")
    found = run(loop, BacktestRequest(FIRST, 52, method))
    at = saved.nav.loc[pd.DatetimeIndex(found.days)].to_numpy()
    assert np.abs(np.array(found.nav) - at).max() < 0.01


@pytest.mark.parametrize("method", ["B1", "B2", "B3", "SP", "SP-CVaR"])
def test_the_measures_are_those_of_the_study(loop, whole, method: str) -> None:
    found = loop.measured(whole[method])
    row = RESULTS.table("runs").query("run == @method + '/validation'")
    if row.empty:
        row = RESULTS.table("runs").query(
            "family == 'final' and method == @method and period == 'validation'"
        )
    row = row.iloc[0]
    for name, value in found.measures.items():
        if name in row.index and isinstance(value, float) and np.isfinite(value) and "time" not in name:
            assert value == pytest.approx(float(row[name]), rel=1e-9, abs=1e-12), name
    done = found.weekly.dropna(subset=["ret"])
    assert len(found.weekly) == WHOLE and len(done) == WHOLE - 1


# ------------------------------------------------------------------------------ steps
def test_a_step_leaves_the_run_before_it_unchanged(loop) -> None:
    before = run_some(loop, BacktestRequest(FIRST, 8, "SP-MS"), 3)
    kept = copy.deepcopy(before)
    first, second = loop.step(before), loop.step(before)
    assert before.done == kept.done == 3 and before.nav == kept.nav
    assert before.parts[-1].state.method_state == kept.parts[-1].state.method_state
    assert np.array_equal(before.parts[-1].state.N, kept.parts[-1].state.N)
    assert first.nav == second.nav and first.done == 4  # the same step gives the same week


def run_some(loop, request: BacktestRequest, weeks: int) -> Run:
    out = Run(request)
    for _ in range(weeks):
        out = loop.step(out)
    return out


def test_a_solver_that_gives_up_is_said_plainly(loop, monkeypatch) -> None:
    from spmm.models import twostage
    from spmm.models.solve import SolverError

    before = run_some(loop, BacktestRequest(FIRST, 5, "SP"), 2)

    def gives_up(*args, **kwargs):
        raise SolverError("no answer")

    monkeypatch.setattr(twostage, "solve", gives_up)
    with pytest.raises(PortError, match="the solver found no answer"):
        loop.step(before)
    assert before.done == 2 and len(before.nav) == 3


def test_the_settings_of_the_visitor_reach_the_loop(loop) -> None:
    study = run_some(loop, BacktestRequest(FIRST, 4, "SP"), 4)
    for changes, nav in (({"theta": 1.0}, None), ({"cost_multiplier": 2.0}, None), ({"leverage": 2.0}, None)):
        other = run_some(loop, BacktestRequest.of(FIRST, 4, "SP", nav, **changes), 4)
        assert other.nav != study.nav, changes
    large = run_some(loop, BacktestRequest.of(FIRST, 4, "SP", 1e9), 4)
    assert large.nav[0] == 1e9
    # a larger fund pays more market impact: its return over the first weeks is lower
    assert large.nav[-1] / large.nav[0] < study.nav[-1] / study.nav[0]


# ------------------------------------------------------------------------------ the end of 2019
def test_a_window_cannot_leave_the_validation_years(loop) -> None:
    days = [w.date for w in loop.weeks()]
    assert (len(days), days[0], days[-1]) == (WHOLE, FIRST, "2019-12-24")
    last = run(loop, BacktestRequest(days[-4], 4, "B3"))
    assert last.days[-1] == LAST_DAY
    with pytest.raises(PortError, match="beyond the validation years"):
        loop.step(Run(BacktestRequest(days[-4], 5, "B3")))
    with pytest.raises(PortError, match="come to its end"):
        loop.step(last)
    with pytest.raises(PortError, match="not a decision day"):
        loop.step(Run(BacktestRequest("2015-08-27", 5, "B3")))


# ------------------------------------------------------------------------------ the visitor's own file
def test_the_file_of_a_visitor_gives_the_same_backtest(loop) -> None:
    file = (REPO / "data" / "processed" / "panel.parquet").read_bytes()
    theirs = EngineAdapter(store=RESULTS, history=False, panel=file)
    assert theirs.every_week() and theirs.capabilities().history
    request = BacktestRequest(FIRST, 6, "SP")
    assert run(theirs.backtests(), request).nav == run(loop, request).nav
    assert theirs.backtests().weeks()[-1].date < LAST_DAY  # the file goes on to 2026: it is cut


def test_another_file_is_refused() -> None:
    other = (REPO / "data" / "processed" / "calendar.parquet").read_bytes()
    for file in (b"not a table", other):
        with pytest.raises(PortError, match="not the prepared panel"):
            EngineAdapter(store=RESULTS, history=False, panel=file).backtests()


def test_a_file_that_ends_early_is_refused(tmp_path) -> None:
    panel = pd.read_parquet(REPO / "data" / "processed" / "panel.parquet")
    dates = panel["date"] if "date" in panel else panel.index.get_level_values(0)
    panel[np.asarray(pd.DatetimeIndex(dates) <= pd.Timestamp("2019-06-28"))].to_parquet(
        tmp_path / "p.parquet"
    )
    with pytest.raises(PortError, match="end on 2019-06-28"):
        EngineAdapter(store=RESULTS, panel=(tmp_path / "p.parquet").read_bytes()).backtests()


# ------------------------------------------------------------------------------ the comparison
def test_the_comparison_is_the_test_of_the_study(loop, whole) -> None:
    from spmm.metrics import deflated_sharpe

    pairs = RESULTS.table("pairs")
    a, b = loop.measured(whole["SP"]), loop.measured(whole["B2"])
    difference, p = loop.difference(a, b)
    row = pairs[
        (pairs.period == "validation")
        & pairs.apply(lambda r: {r["first"], r["second"]} == {"SP", "B2"}, axis=1)
    ]
    assert abs(difference) == pytest.approx(abs(float(row.difference.iloc[0])), rel=1e-9)
    assert p == pytest.approx(float(row.p.iloc[0]), rel=1e-9)
    ledger = RESULTS.facts("ledger")
    found = loop.above_luck(a, ledger["trials"], ledger["weekly_sharpe_variance"])
    excess = a.weekly.excess.dropna().to_numpy()
    assert found == deflated_sharpe(excess, ledger["trials"], ledger["weekly_sharpe_variance"])
    with pytest.raises(PortError, match="same weeks"):
        loop.difference(a, Measured(a.measures, a.weekly.iloc[:-5]))
