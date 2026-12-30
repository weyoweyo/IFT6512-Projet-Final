"""Replay of the chance-constrained model from the decision store: 24 dates, two starting books.

In a file of its own, because its integer programs take longer than all the other methods together.
"""

from __future__ import annotations

import pytest
from lab import DATES, SAME, STORE, largest_difference

from spmm_app.ports import CASH, STUDY


@pytest.mark.parametrize("start", [STUDY, CASH])
def test_the_store_gives_the_books_of_the_study(start: str) -> None:
    assert len(DATES) == 24
    assert largest_difference(STORE, "CC", DATES, start) <= SAME
