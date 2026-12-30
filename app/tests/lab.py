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

# Each control with a value to try, a method that uses it, and a stored week on which it matters.
CONTROLS = {
    "theta": (1.0, "SP", "2013-01-02"),
    "sleeve_weights": ((1.0, 1.0, 0.0, 1.0, 1.0), "SP", "2013-01-02"),
    "lam": (0.02, "SP-CVaR", "2016-02-10"),
    "lam_mv": (10.0, "B3", "2017-01-04"),
    "lam_ms": (0.0, "SP-MS", "2016-02-10"),
    "beta": (0.9, "SP-CVaR", "2016-02-10"),
    "eps": (0.05, "CC", "2016-01-06"),
    "cc_form": ("B", "CC", "2016-01-06"),
    "n": (250, "SP", "2015-09-09"),
    "n_chance": (100, "CC", "2016-01-06"),
    "H": (2, "SP-MS", "2016-02-10"),
    "tree_no": (7, "SP-MS", "2016-02-10"),
    "cap_from_tree": (False, "SP-MS", "2016-02-10"),
    "leverage": (2.0, "SP", "2013-01-02"),
    "trade_share": (0.2, "SP", "2013-01-02"),
    "cost_multiplier": (2.0, "SP", "2013-01-02"),
}


def largest_difference(adapter: EngineAdapter, method: str, dates: list[str], start: str) -> float:
    """Between the books found by ``adapter`` and the saved ones, over some dates."""
    worst = 0.0
    for date in dates:
        saved = STORE.saved(date, method)
        want = {CASH: saved.from_cash, STUDY: saved.book}[start]
        found = adapter.decide(DecisionRequest.of(date, method, start))
        worst = max(worst, float(np.abs(found.book - want).max()))
    return worst
