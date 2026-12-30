"""Replay of the chance-constrained model from the decision store: 24 dates, two starting books.

In a file of its own, because its integer programs take longer than all the other methods together.

The search of an integer program stops at any book whose value is close enough to the optimum: within
``solver.mip_gap`` of it (0.01%), or within the absolute gap of HiGHS, which the study leaves at its
default of 1e-6 of NAV, 0.01 bp. On the kind of machine that produced the study it always stops at
the same book. On another processor it may stop at a neighbour (this happened on GitHub's machines,
in one of the 24 weeks): then the value must agree to within that gap, and the book must keep the
model's promises.
"""

from __future__ import annotations

import platform

import highspy
import numpy as np
import pytest
from lab import DATES, RESULTS, SAME, STORE, largest_difference

from spmm.config import load_config
from spmm_app.ports import CASH, STUDY, DecisionRequest

MACHINE_OF_THE_STUDY = (platform.system(), platform.machine()) == ("Darwin", "arm64")
ABSOLUTE_GAP = 1e-6  # of NAV


def test_the_search_stops_within_a_hundredth_of_a_basis_point() -> None:
    _, gap = highspy.Highs().getOptionValue("mip_abs_gap")
    assert gap == ABSOLUTE_GAP
    weekly = RESULTS.table("weekly")
    cc = weekly[weekly.method == "CC"]
    left = cc.m_obj_bp.abs() * cc.m_mip_gap  # basis points between the book and the bound of the search
    assert (cc.m_status == "optimal").all()
    assert left.max() <= 1e4 * ABSOLUTE_GAP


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
    gap = max(1e4 * ABSOLUTE_GAP, load_config().solver.mip_gap * max(abs(value), abs(saved)))
    assert abs(value - saved) <= gap, (value, saved, difference)
    assert found.info["in_sample_breach"] <= RESULTS.manifest().settings["eps"] + 1e-12
    assert found.usage.max() <= max(1.0, found.usage_before.max()) + 1e-6
