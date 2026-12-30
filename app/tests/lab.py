"""What the tests of the lab share."""

from __future__ import annotations

import numpy as np

from spmm_app.bundle import BundleAdapter
from spmm_app.engine import EngineAdapter
from spmm_app.ports import CASH, STUDY, DecisionRequest

RESULTS = BundleAdapter()
STORE = EngineAdapter(store=RESULTS, history=False)  # what the public site has
DATES = [d.date for d in STORE.dates()]
# The saved books come from the author's laptop. On another processor the last digits may differ.
SAME = 1e-9


def largest_difference(adapter: EngineAdapter, method: str, dates: list[str], start: str) -> float:
    """Between the books found by ``adapter`` and the saved ones, over some dates."""
    worst = 0.0
    for date in dates:
        saved = STORE.saved(date, method)
        want = {CASH: saved.from_cash, STUDY: saved.book}[start]
        found = adapter.decide(DecisionRequest.of(date, method, start))
        worst = max(worst, float(np.abs(found.book - want).max()))
    return worst
