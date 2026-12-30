"""The backtest lab: what is asked, the job that runs it, its ledger, and the page.

The first half needs no data: the steps are played by a stand-in. The second half runs the page on the
prepared data (marked ``data``); windows are short, or repeat runs that the study has saved.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import streamlit as st
import test_app_pages as app
from lab import RESULTS, STORE

from spmm_app import runtime, wiring
from spmm_app.content import backtest_lab as said
from spmm_app.content.methods import METHODS
from spmm_app.engine import EngineAdapter
from spmm_app.ports import LAST_DAY, BacktestRequest, DecisionDate, Measured, PortError, Run
from spmm_app.services import backtests, bench, job, lab, session
from spmm_app.services import statistics as stat
from spmm_app.views import frame
from spmm_app.views.lab import backtest, controls

REPO = Path(__file__).resolve().parents[2]
FIRST = "2013-01-02"
FROZEN = lab.frozen_values(RESULTS)
SAVED = RESULTS.table("weekly").query("run == 'final/B1/validation'")
WEEKS = [DecisionDate(str(d.date()), 15.0, False, "") for d in pd.DatetimeIndex(SAVED.date)]
MONTHS = ("2013-01", "2019-12")


def ask(methods=("B2", "SP"), months=MONTHS, nav=None, in_browser=False, **changes) -> backtests.Plan:
    return backtests.plan(RESULTS, WEEKS, months, methods, nav, FROZEN | changes, in_browser)


# ------------------------------------------------------------------------------ what can be asked
def test_nothing_after_2019_can_be_written_down() -> None:
    for day in ("2020-01-02", "2026-10-28", "2012-12-26", "9999"):
        with pytest.raises(PortError, match="not a day of the validation years"):
            BacktestRequest(day, 10, "SP")
    for weeks in (0, 3, -5, 10.0, True):
        with pytest.raises(PortError, match="at least 4 weeks"):
            BacktestRequest(FIRST, weeks, "SP")
    assert all(w.date < LAST_DAY for w in WEEKS) and len(WEEKS) == 365


def test_costs_are_never_off_and_every_range_holds() -> None:
    for wrong in ({"cost_multiplier": 0.0}, {"leverage": 50.0}, {"allow": True}, {"theta": float("nan")}):
        with pytest.raises(PortError):
            BacktestRequest.of(FIRST, 10, "SP", **wrong)
    with pytest.raises(PortError, match="fund size"):
        BacktestRequest.of(FIRST, 10, "SP", 1.0)


def test_a_window_is_a_run_of_months() -> None:
    assert backtests.months(WEEKS)[0] == "2013-01" and len(backtests.months(WEEKS)) == 84
    assert backtests.window(WEEKS, *MONTHS) == (FIRST, 365)
    first, count = backtests.window(WEEKS, "2015-01", "2016-12")
    assert (first, count) == ("2015-01-07", 104)
    assert min(backtests.window(WEEKS, m, m)[1] for m in backtests.months(WEEKS)) >= 4  # one month is enough
    with pytest.raises(PortError, match="no decision"):
        backtests.window(WEEKS, "2016-02", "2016-01")


def test_every_method_runs_beside_the_settings_of_the_study() -> None:
    plan = ask(METHODS, lam=0.02, theta=1.0)
    for m in METHODS:
        mine, reference = plan.request(m), plan.reference(m)
        assert reference.as_in_the_study and reference in plan.requests and mine in plan.requests
        assert (mine.date, mine.weeks) == (reference.date, reference.weeks)
        wanted = {"theta": 1.0} | ({"lam": 0.02} if m in ("SP-CVaR", "SP-MS") else {})
        assert dict(mine.changes) == ({} if m == "B1" else wanted), m  # B1 uses no forecast
    assert [r.method for r in plan.own] == [m for m in METHODS if m != "B1"]


def test_settings_that_change_nothing_are_not_a_trial() -> None:
    assert ask().own == () and len(set(ask().requests)) == 2
    assert ask(nav=100e6) == ask()  # the size of the study, chosen by its number
    plan = ask(("B2", "SP"), lam_mv=10.0, theta=0.25)
    assert plan.unused == ["lam_mv"]
    assert {r.method for r in plan.own} == {"B2", "SP"}


def test_in_a_browser_cc_and_its_reference_use_form_b() -> None:
    here, there = ask(("CC",), eps=0.05), ask(("CC",), eps=0.05, in_browser=True)
    assert dict(here.request("CC").changes) == {"eps": 0.05} and here.reference("CC").as_in_the_study
    assert dict(there.request("CC").changes) == {"eps": 0.05, "cc_form": "B"}
    assert dict(there.reference("CC").changes) == {"cc_form": "B"}
    assert ask(("CC",), in_browser=True).own == ()  # the same change on both sides is not a trial
    assert dict(ask(("CC",), in_browser=True, cc_form="B").request("CC").changes) == {"cc_form": "B"}


# ------------------------------------------------------------------------------ the job
class Loop:
    """A stand-in for the weekly loop: every week takes one second of a clock of its own."""

    def __init__(self, fails_at: int | None = None) -> None:
        self.now, self.calls, self.fails_at = 0.0, [], fails_at

    def clock(self) -> float:
        return self.now

    def step(self, run: Run) -> Run:
        self.calls.append((run.request.method, run.done))
        self.now += 1.0
        if len(self.calls) == self.fails_at:
            raise PortError("the solver found no answer")
        start = () if run.done else ("0",)
        nav = (run.nav or (1.0,))[-1] * (1 + 0.01 * (len(run.request.method) + run.done))
        return Run(
            run.request,
            (*run.days, *start, str(run.done + 1)),
            (*(run.nav or (1.0,)), nav),
            (*run.parts, object()),
        )


def requests(weeks: int = 6, methods=("B1", "SP", "SP-MS")) -> list[BacktestRequest]:
    return [BacktestRequest(FIRST, weeks, m) for m in methods]


def to_the_end(work: job.Job, loop: Loop, budget: float) -> job.Job:
    while work.status == job.RUNNING:
        work = job.advance(work, loop.step, budget, loop.clock)
    return work


@pytest.mark.parametrize("budget", [0.0, 1.0, 2.5, 7.0, 1000.0])
def test_a_job_gives_the_same_however_it_is_cut(budget: float) -> None:
    whole = to_the_end(job.begin(requests()), Loop(), 1e9)
    cut = to_the_end(job.begin(requests()), Loop(), budget)
    assert cut.status == job.DONE and cut.done == cut.weeks == 18
    assert [r.nav for r in cut.runs] == [r.nav for r in whole.runs]


def test_all_runs_move_through_the_same_weeks_together() -> None:
    loop = Loop()
    work = job.advance(job.begin(requests()), loop.step, 7.0, loop.clock)
    assert [r.done for r in work.runs] == [3, 2, 2] and work.status == job.RUNNING
    assert loop.calls[:4] == [("B1", 0), ("SP", 0), ("SP-MS", 0), ("B1", 1)]


def test_pause_resume_and_cancel() -> None:
    loop = Loop()
    work = job.advance(job.begin(requests()), loop.step, 4.0, loop.clock)
    paused = job.pause(work)
    assert job.advance(paused, loop.step, 4.0, loop.clock) is paused and len(loop.calls) == 4
    ended = to_the_end(job.resume(paused), loop, 3.0)
    assert [r.nav for r in ended.runs] == [r.nav for r in to_the_end(job.begin(requests()), Loop(), 1e9).runs]
    cancelled = job.cancel(work)
    assert cancelled.over and cancelled.done == 4 and job.resume(cancelled).status == job.CANCELLED
    assert job.cancel(ended).status == job.DONE and job.pause(ended).status == job.DONE


def test_a_week_that_fails_leaves_the_weeks_before_it() -> None:
    loop = Loop(fails_at=5)
    before = job.advance(job.begin(requests()), loop.step, 4.0, loop.clock)
    after = job.advance(before, loop.step, 4.0, loop.clock)
    assert after.status == job.FAILED and after.over
    assert after.fault == "SP, week of 1: the solver found no answer"
    assert after.runs == before.runs  # the very same objects
    broken = job.advance(job.begin(requests()), lambda run: 1 / 0)  # not only the faults of a solver
    assert broken.status == job.FAILED and "division by zero" in broken.fault and broken.done == 0


def test_the_same_request_is_run_once_and_a_known_run_not_again() -> None:
    twice = job.begin([*requests(), *requests()])
    assert len(twice.runs) == 3
    done = to_the_end(twice, Loop(), 1e9)
    known = {r.request: r for r in done.runs}
    assert job.begin(requests(), known).status == job.DONE
    more = job.begin([*requests(), BacktestRequest.of(FIRST, 6, "SP", theta=1.0)], known)
    assert more.done == 18 and more.weeks == 24
    loop = Loop()
    to_the_end(more, loop, 1e9)
    assert [m for m, _ in loop.calls] == ["SP"] * 6


def test_the_time_left_is_measured_after_some_weeks() -> None:
    drawing = 1 + job.REDRAW / job.PIECE  # the page is drawn again after each piece of work
    loop, work = Loop(), job.begin(requests(20, ("SP",)))
    for in_browser in (False, True):
        table = 20 * job.WEEK["SP"][in_browser] * drawing
        assert job.remaining(work, in_browser) == pytest.approx(table)
    work = job.advance(work, loop.step, 6.0, loop.clock)
    assert job.remaining(work, in_browser=True) == pytest.approx(14 * drawing)  # one second per week
    slow, quick = (BacktestRequest.of(FIRST, 9, "CC", cc_form=f) for f in "AB")
    assert job.week_seconds(slow, False) > 10 * job.week_seconds(quick, False)
    more = BacktestRequest.of(FIRST, 9, "SP", n=250)
    assert job.week_seconds(more, False) == 2.5 * job.week_seconds(requests(9, ("SP",))[0], False)


def test_every_example_is_short_enough_for_a_browser() -> None:
    for e in said.EXAMPLES:
        plan = ask(e.methods, e.months, in_browser=True, **e.settings)
        assert job.remaining(job.begin(plan.requests), in_browser=True) < job.LONGEST_IN_BROWSER, e.name


# ------------------------------------------------------------------------------ the ledger
def test_the_ledger_has_a_line_before_and_after_every_run() -> None:
    plan = ask(("B2", "SP"), theta=1.0)
    runs = [Run(r) for r in plan.requests]
    one = session.started(session.Ledger(), runs, plan.own, "abc", "12:00")
    assert [(x.event, x.method, x.trial, x.tag, x.weeks_done) for x in one.lines] == [
        ("start", "B2", 1, "", 0),
        ("start", "B2", None, session.REFERENCE, 0),
        ("start", "SP", 2, "", 0),
        ("start", "SP", None, session.REFERENCE, 0),
    ]
    two = session.ended(one, "end", runs, "abc", "12:01", [0.1, 0.2, 0.3, 0.4])
    assert two.lines[:4] == one.lines and [x.score for x in two.lines[4:]] == [0.1, 0.2, 0.3, 0.4]
    assert two.lines[0].parameters == '{"theta": 1.0}' and two.lines[0].window == "2013-01-02, 365 weeks"
    assert list(two.table().columns) == list(backtest.LEDGER_NAMES)


def test_a_setting_is_counted_once_and_a_stopped_run_keeps_its_lines() -> None:
    plan, other = ask(("SP",), theta=1.0), ask(("SP",), theta=1.0, months=("2015-01", "2015-12"))
    runs, ledger = [Run(plan.request("SP"))], session.Ledger()
    for event in ("cancelled", "failed", "end"):
        ledger = session.started(ledger, runs, plan.own, "abc", "12:00")
        ledger = session.ended(ledger, event, runs, "abc", "12:01", [None])
    assert [x.event for x in ledger.lines] == ["start", "cancelled", "start", "failed", "start", "end"]
    assert len(ledger.tried) == 1 and ledger.number(plan.request("SP")) == 1
    # another window is another attempt: choosing the weeks is choosing too
    ledger = session.started(ledger, [Run(other.request("SP"))], other.own, "abc", "12:02")
    assert len(ledger.tried) == 2 and ledger.number(plan.reference("SP")) is None


def test_the_windows_are_counted_too() -> None:
    year, other = ask(("SP",), months=("2015-01", "2015-12")), ask(("SP",), months=("2016-01", "2016-12"))
    ledger = session.Ledger()
    for plan in (year, other, year):
        ledger = session.seen(ledger, plan.requests)
    assert ledger.windows == ((year.date, year.weeks), (other.date, other.weeks)) and not ledger.tried


# ------------------------------------------------------------------------------ the session as one value
class Measuring(Loop):
    """The stand-in, with measures. ``no_measures``: they fail."""

    def __init__(self, fails_at: int | None = None, no_measures: bool = False) -> None:
        super().__init__(fails_at)
        self.no_measures = no_measures

    def measured(self, run: Run) -> Measured:
        if self.no_measures:
            raise ValueError("no measure")
        weekly = pd.DataFrame({"ret": [0.01] * run.done, "excess": 0.01, "rf": 0.0, "empty": False})
        return Measured(weekly=weekly, measures={"S": float(run.nav[-1])})


def desk(loop: Loop) -> bench.Desk:
    return bench.Desk(loop, RESULTS, "abc", "12:00")


@pytest.fixture
def by_the_week(monkeypatch):
    """One week per piece of work."""
    advance = job.advance
    monkeypatch.setattr(job, "advance", lambda work, step: advance(work, step, 0.0))


def worked(b: bench.Bench, loop: Loop, pieces: int = 10_000) -> bench.Bench:
    while b.running and pieces:
        b, pieces = bench.work(b, desk(loop)), pieces - 1
    return b


def events(b: bench.Bench) -> list[tuple[str, str, int]]:
    return [(x.event, x.tag or "own", x.weeks_done) for x in b.ledger.lines]


SMALL = {"months": ("2013-01", "2013-01"), "theta": 1.0}  # five weeks


def test_run_twice_answers_twice_and_logs_once() -> None:
    loop, plan = Measuring(), ask(("SP",), **SMALL)
    first = worked(bench.start(bench.Bench(), plan, desk(loop)), loop)
    assert first.job.status == job.DONE and len(first.outcomes) == 1 and len(loop.calls) == 10
    second = bench.start(first, plan, desk(loop))
    assert second.job.status == job.DONE and len(second.outcomes) == 1 and len(loop.calls) == 10
    assert second.ledger == first.ledger
    assert events(first) == [
        ("start", "own", 0),
        ("start", session.REFERENCE, 0),
        ("end", "own", 5),
        ("end", session.REFERENCE, 5),
    ]
    assert all(x.score is not None for x in first.ledger.lines[2:])


def test_a_new_run_ends_the_open_one_in_the_ledger(by_the_week) -> None:
    loop = Measuring()
    opened = worked(bench.start(bench.Bench(), ask(("SP",), **SMALL), desk(loop)), loop, 3)
    replaced = bench.start(opened, ask(("B2",), **SMALL), desk(loop))
    assert events(replaced)[2:4] == [("cancelled", "own", 2), ("cancelled", session.REFERENCE, 1)]
    assert [x.method for x in replaced.ledger.lines] == ["SP"] * 4 + ["B2"] * 2


def test_a_finished_run_keeps_its_end_line_when_another_one_fails(by_the_week) -> None:
    """Two runs of five weeks: the first one ends, then the tenth week fails."""
    loop = Measuring(fails_at=10)
    failed = worked(bench.start(bench.Bench(), ask(("SP",), **SMALL), desk(loop)), loop)
    assert failed.job.status == job.FAILED and not failed.outcomes
    assert events(failed)[2:] == [("end", "own", 5), ("failed", session.REFERENCE, 4)]
    assert failed.ledger.lines[2].score is not None and failed.ledger.lines[3].score is None
    # the finished one is not run again
    again = worked(bench.start(failed, ask(("SP",), **SMALL), desk(Measuring())), Measuring())
    assert [x[:2] for x in events(again)[4:]] == [("start", session.REFERENCE), ("end", session.REFERENCE)]


def test_a_fault_of_the_measures_is_told_and_logged() -> None:
    loop = Measuring(no_measures=True)
    b = worked(bench.start(bench.Bench(), ask(("SP",), **SMALL), desk(loop)), loop)
    assert b.job.status == job.FAILED and b.job.fault == "the measures: no measure" and not b.outcomes
    assert [x.event for x in b.ledger.lines] == ["start"] * 2 + ["end"] * 2
    assert all(x.score is None for x in b.ledger.lines)


def test_a_late_piece_of_work_does_not_wake_a_stopped_job(by_the_week) -> None:
    loop = Measuring()
    b = worked(bench.start(bench.Bench(), ask(("SP",), **SMALL), desk(loop)), loop, 2)
    for stopped in (bench.pause(b), bench.cancel(b, desk(loop))):
        assert bench.work(stopped, desk(loop)) is stopped
    assert bench.resume(bench.pause(b)).running
    cancelled = bench.cancel(b, desk(loop))
    assert bench.cancel(cancelled, desk(loop)) is cancelled  # its lines are written once


def test_the_session_keeps_a_few_finished_runs() -> None:
    loop, b = Measuring(), bench.Bench()
    for k in range(8):
        plan = ask(("SP",), months=("2013-01", "2013-01"), theta=0.25 + 0.05 * k)
        b = worked(bench.start(b, plan, desk(loop)), loop)
    assert len(b.known) <= bench.KEPT and len(b.ledger.tried) == 7  # one of them is the study's


# ------------------------------------------------------------------------------ how much is luck
def test_a_short_window_leaves_more_to_luck() -> None:
    rng = np.random.default_rng(1)

    def made(weeks: int) -> Measured:
        e = rng.normal(0.001, 0.01, weeks)
        return Measured(weekly=pd.DataFrame({"ret": e, "excess": e, "empty": False}), measures={})

    seen = []
    loop = SimpleNamespace(
        difference=lambda a, b: (0.1, 0.5),
        above_luck=lambda m, trials, variance: seen.append((trials, variance)) or 0.5,
    )
    luck = {}
    for weeks in (103, 364):
        plan = ask(("SP",), theta=1.0)
        ledger = session.started(session.Ledger(), [Run(plan.request("SP"))], plan.own, "abc", "12:00")
        luck[weeks] = backtests.outcome(
            RESULTS, loop, ledger, made(weeks), plan.request("SP"), made(weeks)
        ).luck
    assert luck[364].by_luck == pytest.approx(0.52, abs=0.005)  # the number of the study
    assert luck[103].by_luck == pytest.approx(luck[364].by_luck * np.sqrt(364 / 103))
    assert luck[103].if_unrelated == pytest.approx(stat.best_sharpe_by_luck(48, 1 / 103))
    assert (round(luck[103].by_luck, 2), round(luck[103].if_unrelated, 2)) == (0.98, 1.61)
    assert seen[0] == (48, pytest.approx(seen[1][1] * 364 / 103))  # and the deflated ratio uses the same


def test_a_missing_week_is_not_a_small_difference() -> None:
    plan = ask(("SP",))
    saved = RESULTS.table("weekly").query("run == 'final/SP/validation'")[["date", "ret"]].dropna()

    def gap(weekly: pd.DataFrame) -> float:
        return backtests.gap_to_the_saved_run(
            RESULTS, plan.reference("SP"), Measured(weekly=weekly, measures={})
        )

    assert gap(saved) == 0.0 and gap(saved.iloc[:50]) == 0.0
    moved = saved.assign(ret=saved.ret + np.where(np.arange(len(saved)) == 7, 0.003, 0.0))
    assert gap(moved) == pytest.approx(0.003)
    shifted = saved.assign(date=pd.DatetimeIndex(saved.date) + pd.Timedelta(days=1))
    assert gap(shifted) == float("inf") and gap(saved.iloc[:0]) == float("inf")


# ------------------------------------------------------------------------------ the page without the data
@pytest.fixture
def no_data(monkeypatch):
    monkeypatch.setattr(wiring, "decisions", lambda: STORE)


@pytest.mark.parametrize("browser", [True, False])
def test_without_data_the_page_says_how_to_get_them(no_data, monkeypatch, browser: bool) -> None:
    where = runtime.Runtime(runtime.BROWSER if browser else runtime.LOCAL, "3", "x")
    monkeypatch.setattr(runtime, "current", lambda: where)
    at = app.open_app("backtests")
    assert not at.exception and not at.error
    text = app.text_of(at)
    assert ("which this site does not carry" in text) == browser
    assert (said.STAYS_IN_BROWSER if browser else said.STAYS_ON_SERVER) in text
    assert at.code[0].value == said.COMMAND
    assert not [b for b in at.button if b.label == "Run"] and not at.dataframe
    assert said.COMMAND in (REPO / "README.md").read_text(encoding="utf-8")


def test_a_wrong_file_is_refused_in_words(no_data, monkeypatch) -> None:
    file = SimpleNamespace(file_id="7", getvalue=lambda: b"not a table")
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: file)
    monkeypatch.setattr(frame, "announce", lambda key, message: None)
    at = app.open_app("backtests")
    assert not at.exception
    assert at.error[0].value.startswith("This file cannot be used: this file is not the prepared panel")
    assert controls.ENGINE not in at.session_state


# ------------------------------------------------------------------------------ the page with the data
@pytest.fixture
def timer(monkeypatch):
    """The harness has no timer. This one does the work at once, ``left`` times, then stops."""
    left = SimpleNamespace(left=10_000)

    def after(work) -> None:
        if left.left > 0:
            left.left -= 1
            work()
            st.rerun()

    monkeypatch.setattr(frame, "after_the_paint", after)
    return left


def press(at, label: str):
    next(b for b in at.button if b.label == label).click().run()
    assert not at.exception, at.exception
    return at


def with_column(at, name: str) -> list[pd.DataFrame]:
    """The tables of the page that have this column."""
    return [d.value for d in at.dataframe if name in d.value.columns]


SHORT = {"window": ["2013-01", "2013-02"], "run": ["B2", "SP-CVaR"]}  # nine weeks


@pytest.mark.data
def test_a_short_window_shows_how_it_trades_and_no_ratio(timer) -> None:
    at = press(app.open_app("backtests", **SHORT, theta="1.0"), "Run")
    text = app.text_of(at)
    assert at.success[0].value == (
        "With the settings of the study, B2, SP-CVaR give the run that the study saved, week by week."
    )
    assert "Mechanics only" in text and "Returns and costs over the window." in text
    (first,) = with_column(at, "gross")
    assert list(first.settings) == [backtests.YOURS, backtests.STUDYS] * 2
    assert list(first.columns) == ["method", "settings", "gross", "costs", "return"]  # no ratio, no interval
    mine = at.session_state[backtest.BENCH]
    assert [x.event for x in mine.ledger.lines] == ["start"] * 4 + ["end"] * 4 and len(mine.ledger.tried) == 2
    # the return is that of the window, and what the page plots ends there
    wealth, order = backtests.over_time(mine.outcomes[0], "wealth")
    assert order == [backtests.YOURS, backtests.STUDYS, "cash"]
    last = wealth[wealth.series == backtests.YOURS].value.iloc[-1]
    assert first["return"].iloc[0] == pytest.approx(100 * (last - 1))
    # the same again: the answer is there at once, nothing is run or logged twice, and it is no new trial
    press(at, "Run")
    again = at.session_state[backtest.BENCH]
    assert again.ledger == mine.ledger and again.job.done == mine.job.done and timer.left > 9_000
    assert with_column(at, "gross")[0].equals(first)
    assert "settings tried: 2, windows looked at: 1" in at.expander[-1].label


@pytest.mark.data
@pytest.mark.parametrize(
    "gap, kind, words",
    [
        (1e-4, "warning", "can explain so little"),
        (0.003, "error", "0.3%. That is no matter of rounding"),
        (float("inf"), "error", "from the saved run. That is no matter of rounding"),
    ],
)
def test_the_size_of_a_gap_with_the_saved_run_decides(timer, monkeypatch, gap, kind, words) -> None:
    monkeypatch.setattr(backtests, "gap_to_the_saved_run", lambda results, request, found: gap)
    at = press(app.open_app("backtests", window=SHORT["window"], run="B2"), "Run")
    assert not at.success and words in getattr(at, kind)[0].value
    assert bool(at.error) == (kind == "error")
    if kind == "error":
        assert "do not trust the lab" in at.error[0].value


@pytest.mark.data
def test_a_run_can_be_paused_resumed_and_cancelled(timer, monkeypatch) -> None:
    advance = job.advance
    monkeypatch.setattr(job, "advance", lambda work, step: advance(work, step, 0.0))  # one week per run
    whole = press(app.open_app("backtests", **SHORT), "Run").session_state[backtest.BENCH].job
    timer.left = 5
    at = press(app.open_app("backtests", **SHORT), "Run")
    work = at.session_state[backtest.BENCH].job
    assert work.done == 5 and work.status == job.RUNNING
    assert not with_column(at, "gross") and with_column(at, "event")  # no measure before the end
    timer.left = 5
    press(at, "Pause")
    assert at.session_state[backtest.BENCH].job.done == 5 and timer.left == 5
    timer.left = 10_000
    press(at, "Resume")
    ended = at.session_state[backtest.BENCH].job
    assert ended.status == job.DONE and [r.nav for r in ended.runs] == [r.nav for r in whole.runs]
    # cancelled: said in words, and kept in the ledger
    timer.left = 3
    at = press(app.open_app("backtests", **SHORT), "Run")
    timer.left = 0
    press(at, "Cancel")
    assert at.info[0].value.startswith("Cancelled after 3 of ")
    lines = at.session_state[backtest.BENCH].ledger.lines
    assert [x.event for x in lines] == ["start"] * 2 + ["cancelled"] * 2
    assert [x.weeks_done for x in lines[2:]] == [2, 1]


@pytest.mark.data
def test_a_failed_week_is_told_and_logged(timer, monkeypatch) -> None:
    from spmm.models import twostage
    from spmm.models.solve import SolverError

    solve, calls = twostage.solve, []

    def gives_up(*args, **kwargs):
        calls.append(1)
        if len(calls) > 3:
            raise SolverError("no answer")
        return solve(*args, **kwargs)

    monkeypatch.setattr(twostage, "solve", gives_up)
    at = press(app.open_app("backtests", window=SHORT["window"], run="SP"), "Run")
    assert at.error[0].value.startswith("The backtest stopped after 3 of ")
    assert "SP, week of" in at.error[0].value and "the solver found no answer" in at.error[0].value
    assert [x.event for x in at.session_state[backtest.BENCH].ledger.lines] == ["start", "failed"]


@pytest.mark.data
def test_a_job_that_is_too_long_for_a_browser_is_refused(timer, monkeypatch) -> None:
    monkeypatch.setattr(runtime, "current", lambda: runtime.Runtime(runtime.BROWSER, "3", "emscripten"))
    at = press(app.open_app("backtests", run=["SP-MS"], lam_ms="0.0"), "Run")
    assert at.warning[0].value.startswith("This would take about 7 minutes in a browser")
    assert backtest.BENCH not in at.session_state
    at = press(app.open_app("backtests", window=SHORT["window"], run=["CC"]), "Run")
    assert at.session_state[backtest.BENCH].job.status == job.DONE and said.FORM_B in app.text_of(at)


@pytest.mark.data
def test_an_example_fills_the_form(timer) -> None:
    timer.left = 1
    for example in said.EXAMPLES:
        at = press(app.open_app("backtests", leverage="2.0", run="B1", size="$10M"), example.name)
        plan = at.session_state[backtest.BENCH].plan
        assert plan.methods == example.methods and dict(plan.changes) == dict(example.settings)
        assert plan.nav is None and (plan.date, plan.weeks) == backtests.window(WEEKS, *example.months)
        timer.left = 1


@pytest.mark.data
def test_the_example_with_a_lower_price_is_the_saved_variant() -> None:
    """The whole answer for a setting that the study ran too: SP-CVaR with a price of 0.02."""
    loop = EngineAdapter(store=RESULTS).backtests()
    plan = ask(("SP-CVaR",), lam=0.02)
    work = job.begin(plan.requests)
    ledger = session.started(session.Ledger(), work.runs, plan.own, "abc", "12:00")
    while work.status == job.RUNNING:
        work = job.advance(work, loop.step, 60.0)
    mine, reference = (loop.measured(work.run(r)) for r in plan.requests)
    o = backtests.outcome(RESULTS, loop, ledger, reference, plan.request("SP-CVaR"), mine)
    runs = RESULTS.table("runs").set_index("run")
    table = backtests.summary([o])
    for row, name in zip(
        table.itertuples(), ("lambda/0.02/recourse", "final/SP-CVaR/validation"), strict=True
    ):
        saved = runs.loc[name]
        assert row.sharpe == pytest.approx(saved.sharpe, rel=1e-9)
        assert row[3] == pytest.approx(saved.net_annual_return, rel=1e-9)  # "return" is a word of Python
        assert row.max_drawdown == pytest.approx(saved.max_drawdown, rel=1e-9)
        assert row.turnover == pytest.approx(saved.turnover, rel=1e-9)
    assert backtests.gap_to_the_saved_run(RESULTS, plan.reference("SP-CVaR"), reference) < 1e-9
    assert backtests.gap_to_the_saved_run(RESULTS, plan.request("SP-CVaR"), mine) is None
    assert o.difference == pytest.approx(table.sharpe[0] - table.sharpe[1], abs=2e-3) and 0 < o.p < 1
    assert (o.luck.trial, o.luck.here, o.luck.study) == (1, 1, 47) and not o.luck.excluded
    # the largest fall runs from the peak to the lowest point after it
    start, low = backtests.largest_fall(mine)
    line = backtests.over_time(o, "wealth")[0].query("series == @backtests.YOURS").set_index("date").value
    assert 1 - line[low] / line[start] == pytest.approx(runs.loc["lambda/0.02/recourse"].max_drawdown)


@pytest.mark.data
def test_a_session_leaves_the_study_as_it_was(timer) -> None:
    def state() -> tuple:
        watched = [REPO / "RESEARCH_LOG.md", REPO / "results" / "selected.json"]
        digests = [hashlib.sha256(f.read_bytes()).hexdigest() for f in watched]
        files = [
            (str(f), f.stat().st_mtime_ns)
            for folder in ("results", "data/processed", "data/raw")
            for f in sorted((REPO / folder).rglob("*"))
        ]
        return digests, files

    before = state()
    press(app.open_app("backtests", **SHORT, size="$250M", cost_multiplier="2.0"), "Run")
    press(app.open_app("decision", solve="B2"), "Solve")
    assert state() == before


@pytest.mark.data
def test_the_file_of_a_visitor_opens_the_lab_for_that_session_only(no_data, timer, monkeypatch) -> None:
    content = (REPO / "data" / "processed" / "panel.parquet").read_bytes()
    file = SimpleNamespace(file_id="8", getvalue=lambda: content)
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: file)
    monkeypatch.setattr(frame, "announce", lambda key, message: None)
    at = press(app.open_app("backtests", window=SHORT["window"], run="B2"), "Run")
    assert at.success and at.session_state[backtest.BENCH].job.status == job.DONE
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: None)
    other = app.open_app("backtests")  # another visitor
    assert not [b for b in other.button if b.label == "Run"]


# ------------------------------------------------------------------------------ the words
def test_the_verdict_fits_the_number() -> None:
    def outcome(sharpe_mean: float, deflated: float) -> backtests.Outcome:
        rng = np.random.default_rng(0)
        noise = rng.normal(0, 0.01, 200)
        made = [
            SimpleNamespace(
                weekly=pd.DataFrame({"ret": e, "excess": e, "empty": False}).assign(rf=0.0), measures={}
            )
            for e in (noise - noise.mean() + sharpe_mean, noise)
        ]
        return backtests.Outcome("SP", *made, 0.1, 0.5, backtests.Luck(2, 3, 47, 0.52, 0.85, deflated))

    assert backtest._compared(outcome(0.003, 0.99)).endswith(
        "For settings so alike, that is more than luck alone would give."
    )
    assert backtest._compared(outcome(0.0005, 0.30)).endswith("Luck is not excluded.")
    below = backtest._compared(outcome(-0.001, 0.01))
    assert below.endswith("There is no gain over cash to explain.")
    assert "setting 2 of 3 in this session, after 47 backtests of the study" in below
    assert "the highest of 50 settings" in below and "0.52 if they are as alike" in below
    assert "0.85 if they have nothing in common" in below and not re.search(r"-\d", below)  # real minus signs
