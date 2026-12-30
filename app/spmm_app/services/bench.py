"""A session of the backtest lab as one value: the plan, its job, the answer, the ledger.

Every function takes the session and gives the next one. The page stores it in one step, so a click that
interrupts the page never leaves a job without its ledger lines, or a ledger without its job.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from ..ports import BacktestRequest, Backtests, Measured, Results, Run
from . import backtests, session
from . import job as jobs

KEPT = 12  # finished runs that stay in the session, so that a reference is run once


@dataclass(frozen=True, eq=False)
class Bench:
    plan: backtests.Plan | None = None
    job: jobs.Job | None = None
    outcomes: tuple[backtests.Outcome, ...] = ()  # empty until the job is done
    ledger: session.Ledger = field(default_factory=session.Ledger)
    known: Mapping[BacktestRequest, Run] = field(default_factory=dict)

    @property
    def running(self) -> bool:
        return self.job is not None and self.job.status == jobs.RUNNING


@dataclass(frozen=True)
class Desk:
    """What a step needs beside the session: the weekly loop, the saved results, and two texts."""

    loop: Backtests
    results: Results
    code: str  # version of the research code, for the ledger
    now: str  # UTC


def start(bench: Bench, plan: backtests.Plan, desk: Desk) -> Bench:
    """A new job. One that is still open is cancelled first; nothing is run twice."""
    bench = cancel(bench, desk)
    job = jobs.begin(plan.requests, bench.known)
    new = [r for r in job.runs if not r.finished]
    ledger = session.started(bench.ledger, new, plan.own, desk.code, desk.now)
    ledger = session.seen(ledger, plan.requests)
    bench = replace(bench, plan=plan, job=job, outcomes=(), ledger=ledger)
    return _answered(bench, desk) if job.status == jobs.DONE else bench


def work(bench: Bench, desk: Desk) -> Bench:
    """One piece of the job; at its end, the ledger lines, and the answer if it is done. A job that was
    paused or cancelled in the meantime stays as it is."""
    if not bench.running:
        return bench
    job = jobs.advance(bench.job, desk.loop.step)
    bench = replace(bench, job=job)
    if job.status == jobs.DONE:
        return _closed(_answered(bench, desk), "end", desk)
    return _closed(bench, "failed", desk) if job.status == jobs.FAILED else bench


def cancel(bench: Bench, desk: Desk) -> Bench:
    if bench.job is None or bench.job.over:
        return bench
    return _closed(replace(bench, job=jobs.cancel(bench.job)), "cancelled", desk)


def pause(bench: Bench) -> Bench:
    return replace(bench, job=jobs.pause(bench.job))


def resume(bench: Bench) -> Bench:
    return replace(bench, job=jobs.resume(bench.job))


def _answered(bench: Bench, desk: Desk) -> Bench:
    """The measures of every run and the comparison of each method. A fault here ends the job as failed."""
    plan, job = bench.plan, bench.job
    try:
        measured = {r.request: desk.loop.measured(r) for r in job.runs}
        outcomes = tuple(_outcome(bench, desk, m, measured) for m in plan.methods)
    except Exception as exc:  # told on the page, as a fault of a week is
        return replace(bench, job=replace(job, status=jobs.FAILED, fault=f"the measures: {exc}"))
    return replace(bench, outcomes=outcomes)


def _outcome(bench: Bench, desk: Desk, method: str, measured: Mapping[BacktestRequest, Measured]):
    mine, study = bench.plan.request(method), bench.plan.reference(method)
    yours = measured[mine] if mine in bench.plan.own else None
    return backtests.outcome(desk.results, desk.loop, bench.ledger, measured[study], mine, yours)


def _closed(bench: Bench, event: str, desk: Desk) -> Bench:
    """The last ledger lines of a job: "end" with its score for a run that came to its end, ``event``
    for the others. A run that was known before the job started has its lines already."""
    mine = [r for r, solved in zip(bench.job.runs, bench.job.solved, strict=True) if solved or not r.finished]
    ledger = bench.ledger
    for run in mine:
        how, score = ("end", _score(desk.loop, run)) if run.finished else (event, None)
        ledger = session.ended(ledger, how, [run], desk.code, desk.now, [score])
    known = dict(bench.known) | {r.request: r for r in bench.job.runs if r.finished}
    return replace(bench, ledger=ledger, known=dict(list(known.items())[-KEPT:]))


def _score(loop: Backtests, run: Run) -> float | None:
    try:
        return float(loop.measured(run).measures["S"])
    except Exception:  # the page says what went wrong; the line stays without a score
        return None
