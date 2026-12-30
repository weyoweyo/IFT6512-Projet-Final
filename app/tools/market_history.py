"""Can market history be worked back from the published books? The build stops if it can.

The site publishes no downloaded price, return or volume series. A book is a position in dollars: when
it is not traded, it moves with the market. Exact books week after week therefore give returns away,
because the value of the fund is published too, and because two methods that held a position without
trading it agree on its move. The bundle holds means over some weeks, rounded to 1% of the NAV.

:func:`share_found` plays the reader who tries. Its yardstick is the market of the validation years; the
test years are not opened for this.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations

import numpy as np

AGREE = 1e-5  # two methods this close are taken for the market itself
RIGHT = 0.01  # a guess this close to the true move, in proportion, is right
SMALL = 2e-3  # positions below this share of the NAV say nothing
ALLOWED = 0.01  # share of the moves that a reader may find; chance alone finds some


def share_found(books: Sequence[np.ndarray], navs: Sequence[np.ndarray], level: np.ndarray) -> float:
    """Share of the moves of the market that the books give away.

    ``books``: per method, dates × instruments, shares of the NAV; ``navs``: per method, the NAV on the
    same dates; ``level``: the true value of one dollar in each instrument on these dates.
    """
    truth = level[1:] / level[:-1] - 1
    moves = []
    for book, nav in zip(books, navs, strict=True):
        dollars = book * nav[:, None]
        held = (np.abs(book[1:]) > SMALL) & (np.abs(book[:-1]) > SMALL)
        with np.errstate(divide="ignore", invalid="ignore"):
            moves.append(np.where(held, dollars[1:] / dollars[:-1] - 1, np.nan))
    found = np.zeros(truth.shape, dtype=bool)
    for a, b in combinations(moves, 2):
        guess = (a + b) / 2
        with np.errstate(invalid="ignore"):
            agree = np.abs(a - b) < AGREE
            right = np.abs(guess - truth) <= RIGHT * np.abs(truth)
        found |= agree & right & (truth != 0)
    return float(found.mean())


def by_blocks(values: np.ndarray, block: int) -> np.ndarray:
    """Means over ``block`` rows in a row; the last block may be shorter."""
    return np.array([values[k : k + block].mean(axis=0) for k in range(0, len(values), block)])
