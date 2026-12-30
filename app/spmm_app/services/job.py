"""A backtest job: several backtests over the same weeks, done in steps that a page can show and stop.

A job never changes: a step gives a new job. So a step that fails, or a visitor who presses Pause, never
leaves half a week behind, and the same steps give the same result however they are cut.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from time import perf_counter

from ..ports import BacktestRequest, Run

RUNNING, PAUSED, DONE, CANCELLED, FAILED = "running", "paused", "done", "cancelled", "failed"
OVER = (DONE, CANCELLED, FAILED)
PIECE = 1.5  # seconds of work between two looks at the page: a click on Pause waits this long at most


@dataclass(frozen=True, eq=False)
class Job:
    runs: tuple[Run, ...]
    seconds: tuple[float, ...]  # spent on each run by this job
    solved: tuple[int, ...]  # weeks of each run done by this job; the others were known before
    status: str = RUNNING
    fault: str = ""  # why it failed

    @property
    def weeks(self) -> int:
        return sum(r.request.weeks for r in self.runs)

    @property
    def done(self) -> int:
        return sum(r.done for r in self.runs)

    @property
    def over(self) -> bool:
        return self.status in OVER

    def run(self, request: BacktestRequest) -> Run:
        return next(r for r in self.runs if r.request == request)


def begin(requests: Iterable[BacktestRequest], known: Mapping[BacktestRequest, Run] | None = None) -> Job:
    """A new job. The same request is run once; a finished run that is ``known`` is not run again."""
    known = known or {}
    runs = tuple(known.get(r) or Run(r) for r in dict.fromkeys(requests))
    job = Job(runs, (0.0,) * len(runs), (0,) * len(runs))
    return replace(job, status=DONE) if _next(job) is None else job


def advance(
    job: Job,
    step: Callable[[Run], Run],
    budget: float = PIECE,
    clock: Callable[[], float] = perf_counter,
) -> Job:
    """Do weeks for about ``budget`` seconds: at least one week, and never a part of one."""
    if job.status != RUNNING:
        return job
    start = clock()
    while (k := _next(job)) is not None:
        run, began = job.runs[k], clock()
        try:
            further = step(run)
        except Exception as exc:  # a fault of one week stops the job and is told; what is done stays
            week = run.days[-1] if run.days else run.request.date
            return replace(job, status=FAILED, fault=f"{run.request.method}, week of {week}: {exc}")
        ended = clock()
        job = replace(
            job,
            runs=_at(job.runs, k, further),
            seconds=_at(job.seconds, k, job.seconds[k] + ended - began),
            solved=_at(job.solved, k, job.solved[k] + 1),
        )
        if ended - start >= budget:
            break
    return replace(job, status=DONE) if _next(job) is None else job


def _next(job: Job) -> int | None:
    """The run that is furthest behind, so that all of them move through the same weeks together."""
    open_ = [k for k, r in enumerate(job.runs) if not r.finished]
    return min(open_, key=lambda k: job.runs[k].done, default=None)


def _at(values: tuple, k: int, value) -> tuple:
    return (*values[:k], value, *values[k + 1 :])


def pause(job: Job) -> Job:
    return replace(job, status=PAUSED) if job.status == RUNNING else job


def resume(job: Job) -> Job:
    return replace(job, status=RUNNING) if job.status == PAUSED else job


def cancel(job: Job) -> Job:
    return job if job.over else replace(job, status=CANCELLED)


# ------------------------------------------------------------------------------ how long it takes
# Seconds of one week with the settings of the study: on the author's laptop, and in Chrome on it.
WEEK = {
    "B1": (0.002, 0.004),
    "B2": (0.005, 0.012),
    "B3": (0.005, 0.009),
    "CC": (1.2, 5.4),  # Form A, an integer program: 0.2 to 8 seconds on the laptop
    "SP": (0.05, 0.19),
    "SP-CVaR": (0.055, 0.22),
    "SP-MS": (0.3, 0.45),
}
FORM_B = (0.04, 0.19)
REDRAW = 0.45  # seconds between two pieces of work: the page is drawn again
TRUSTED = 5  # weeks after which the measured speed replaces the table
LONGEST_IN_BROWSER = 300.0  # seconds; a longer job is refused there


def week_seconds(request: BacktestRequest, in_browser: bool) -> float:
    """Expected time of one week. More scenarios make the linear programs larger, in proportion."""
    asked = dict(request.changes)
    form_b = request.method == "CC" and asked.get("cc_form") == "B"
    seconds = (FORM_B if form_b else WEEK[request.method])[in_browser]
    if request.method == "CC":
        seconds *= asked.get("n_chance", 250) / 250
    elif request.method not in ("B1", "B3"):
        seconds *= max(asked.get("n", 100) / 100, 1.0)
    return seconds


def remaining(job: Job, in_browser: bool) -> float:
    """Expected seconds until the end: at the speed measured so far, or from the table at first."""
    total = 0.0
    for run, spent, solved in zip(job.runs, job.seconds, job.solved, strict=True):
        speed = spent / solved if solved >= TRUSTED else week_seconds(run.request, in_browser)
        total += (run.request.weeks - run.done) * speed
    return total * (1 + REDRAW / PIECE)
