"""Replay of the chance-constrained model from the decision store: 24 dates, two starting books.

In a file of its own, because its integer programs take longer than all the other methods together.

The search of an integer program may stop at any book whose value is within a small gap of the
optimum (``solver.mip_gap`` of ``config.yaml``). On the kind of machine that produced the study it
always stops at the same one. On another processor it may stop at a neighbour (this happened on
GitHub's machines): then the value must agree to within that gap, and the book must keep the
model's promises.
"""

from __future__ import annotations

import platform

import numpy as np
import pytest
from lab import DATES, RESULTS, SAME, STORE, largest_difference

from spmm.config import load_config
from spmm_app.ports import CASH, STUDY, DecisionRequest

MACHINE_OF_THE_STUDY = (platform.system(), platform.machine()) == ("Darwin", "arm64")


def test_from_cash_the_store_gives_the_same_books() -> None:
    assert len(DATES) == 24
    assert largest_difference(STORE, "CC", DATES, CASH) <= SAME


@pytest.mark.parametrize("date", DATES)
def test_the_store_gives_the_books_of_the_study(date: str) -> None:
    found = STORE.decide(DecisionRequest.of(date, "CC", STUDY))
    difference = float(np.abs(found.book - STORE.saved(date, "CC").book).max())
    if MACHINE_OF_THE_STUDY or difference <= SAME:
        assert difference <= SAME
        return
    terms = RESULTS.table("lab/terms")
    saved = float(terms[(terms.date == date) & (terms.method == "CC")].objective_bp.iloc[0])
    value = found.info["obj_bp"]
    gap = load_config().solver.mip_gap
    assert abs(value - saved) <= gap * max(abs(value), abs(saved)), (value, saved, difference)
    assert found.info["in_sample_breach"] <= RESULTS.manifest().settings["eps"] + 1e-12
    assert found.usage.max() <= max(1.0, found.usage_before.max()) + 1e-6
