"""Solve saved decisions of the study again where the app runs, and compare the books.

It shows that the models give the study's answers here: the same code, the same inputs and the
same book before the decision must give the same book after it.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

from ..ports import STUDY, DecisionRequest, Decisions

SAME = 1e-9  # largest difference of a position, as a share of NAV

# One stored week for each method, calm and stressed ones; for CC a week that its integer program solves fast.
WEEKS = {
    "B1": "2018-12-26",
    "B2": "2015-08-26",
    "B3": "2016-07-06",
    "CC": "2014-01-08",
    "SP": "2018-12-26",
    "SP-CVaR": "2015-08-26",
    "SP-MS": "2017-01-04",
}


@dataclass(frozen=True)
class Replayed:
    method: str
    date: str
    difference: float  # largest difference of a position between the book found here and the saved one
    held: int  # instruments in the saved book: an empty book would prove little
    seconds: float

    @property
    def same(self) -> bool:
        return self.difference <= SAME


def replay(decisions: Decisions, weeks: dict[str, str] = WEEKS) -> Iterator[Replayed]:
    for method, date in weeks.items():
        saved = decisions.saved(date, method)
        found = decisions.decide(DecisionRequest.of(date, method, STUDY))
        gap = float(np.abs(found.book - saved.book).max())
        yield Replayed(method, date, gap, int((np.abs(saved.book) > SAME).sum()), found.seconds)
