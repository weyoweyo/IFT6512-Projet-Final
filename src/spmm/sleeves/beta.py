"""BETA: long-only risk parity over 21 instruments (spec 04)."""

from __future__ import annotations

import numpy as np

from spmm.sleeves.common import risk_budget
from spmm.universe import COMMODITY, EQUITY_MARKETS, RATES_FUT, UNIVERSE, N, idx

UNIV = idx(UNIVERSE["BETA"])
_CLASSES = (EQUITY_MARKETS, RATES_FUT, COMMODITY)


def budgets() -> np.ndarray:
    """b_i = 1 / (3 n_class(i)) in the order of the BETA universe."""
    return np.concatenate([np.full(len(c), 1.0 / (3 * len(c))) for c in _CLASSES])


def score(
    C: np.ndarray, available: np.ndarray, clip: float = 2.0, tol: float = 1e-10, max_sweeps: int = 500
) -> np.ndarray:
    """Z^BETA = min(2, y_i / sqrt(mean_j y_j^2)) on the available instruments of the universe.

    Instruments without a volatility yet get score 0; the budgets of the remaining
    instruments are renormalised to sum to one.
    """
    Z = np.zeros(N)
    members = UNIV[available[UNIV]]
    if len(members) == 0:
        return Z
    b = budgets()[available[UNIV]]
    b = b / b.sum()
    y, _ = risk_budget(C[np.ix_(members, members)], b, tol, max_sweeps)
    Z[members] = np.minimum(clip, y / np.sqrt(np.mean(y * y)))
    return Z
