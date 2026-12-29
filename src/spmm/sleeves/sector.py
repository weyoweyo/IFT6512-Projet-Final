"""SECTOR: 6- and 12-month momentum across the nine sector ETFs (spec 08)."""

from __future__ import annotations

import numpy as np

from spmm.sleeves.common import grank, risk_adjusted_return
from spmm.universe import UNIVERSE, N, idx

UNIV = idx(UNIVERSE["SECTOR"])


def score(cs: np.ndarray, t: int, windows=(126, 252)) -> np.ndarray:
    parts = [grank(risk_adjusted_return(cs, t, 0, w)[UNIV]) for w in windows]
    Z = np.zeros(N)
    Z[UNIV] = np.nan_to_num(grank(np.mean(parts, axis=0)))
    return Z
