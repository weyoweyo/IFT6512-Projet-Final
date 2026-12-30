"""The ledger of a session: every backtest that the visitor starts, kept as the study keeps its own.

One line before the first week, one line after the last, with the score S. A run that was cancelled or
failed keeps its lines. Choosing the weeks is choosing too: the windows are counted, also those of the
study's settings. The ledger lives in the session, can be downloaded, and is never written into the
project: ``RESEARCH_LOG.md`` is the record of the study.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace

import pandas as pd

from ..ports import BacktestRequest, Run

REFERENCE = "settings of the study"


@dataclass(frozen=True)
class Line:
    time: str  # UTC
    event: str  # start, end, cancelled, failed
    trial: int | None  # number of the setting in this session; None for the settings of the study
    method: str
    parameters: str  # what differs from the study, as JSON
    code: str
    window: str  # first decision day and number of weeks
    tag: str
    weeks_done: int
    score: float | None  # S of the study's rule, on the end line


@dataclass(frozen=True)
class Ledger:
    lines: tuple[Line, ...] = ()
    tried: tuple[BacktestRequest, ...] = ()  # each one is a trial, in the order of the first start
    windows: tuple[tuple[str, int], ...] = ()  # first day and weeks of every window that was asked for

    def number(self, request: BacktestRequest) -> int | None:
        """1 for the first setting that was tried here; None for the settings of the study."""
        return self.tried.index(request) + 1 if request in self.tried else None

    def table(self) -> pd.DataFrame:
        return pd.DataFrame([asdict(line) for line in self.lines])


def started(
    ledger: Ledger, runs: Sequence[Run], own: Sequence[BacktestRequest], code: str, now: str
) -> Ledger:
    """A start line for every run. ``own``: the requests that are trials of the visitor."""
    new = [r.request for r in runs if r.request in own and r.request not in ledger.tried]
    ledger = replace(ledger, tried=(*ledger.tried, *dict.fromkeys(new)))
    return _with(ledger, "start", runs, code, now, [None] * len(runs))


def seen(ledger: Ledger, requests: Sequence[BacktestRequest]) -> Ledger:
    """The windows of these requests have been looked at."""
    asked = [(r.date, r.weeks) for r in requests]
    return replace(ledger, windows=tuple(dict.fromkeys((*ledger.windows, *asked))))


def ended(
    ledger: Ledger, event: str, runs: Sequence[Run], code: str, now: str, scores: Sequence[float | None]
) -> Ledger:
    """``event``: end, cancelled or failed."""
    return _with(ledger, event, runs, code, now, scores)


def _with(ledger: Ledger, event: str, runs, code: str, now: str, scores) -> Ledger:
    lines = []
    for run, score in zip(runs, scores, strict=True):
        r, number = run.request, ledger.number(run.request)
        changed = dict(r.changes) | ({} if r.nav is None else {"nav": r.nav})
        lines.append(
            Line(
                time=now,
                event=event,
                trial=number,
                method=r.method,
                parameters=json.dumps(changed, sort_keys=True),
                code=code,
                window=f"{r.date}, {r.weeks} weeks",
                tag="" if number else REFERENCE,
                weeks_done=run.done,
                score=score,
            )
        )
    return replace(ledger, lines=(*ledger.lines, *lines))
