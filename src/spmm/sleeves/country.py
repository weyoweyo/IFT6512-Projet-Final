"""COUNTRY: value and momentum across 11 equity markets (spec 07)."""

from __future__ import annotations

import numpy as np

from spmm.sleeves.common import grank, risk_adjusted_return
from spmm.universe import UNIVERSE, N, idx

UNIV = idx(UNIVERSE["COUNTRY"])


def combine(mom: np.ndarray, val: np.ndarray) -> np.ndarray:
    """grank(0.5 s_mom + 0.5 s_val); a market without value uses s_mom alone."""
    s_mom, s_val = grank(mom), grank(val)
    avg = np.where(np.isnan(s_val), s_mom, 0.5 * (s_mom + s_val))
    return grank(avg)


def score(cs: np.ndarray, t: int, mom=(21, 252), val=(252, 1260)) -> np.ndarray:
    m = risk_adjusted_return(cs, t, *mom)[UNIV]
    v = -risk_adjusted_return(cs, t, *val)[UNIV]
    Z = np.zeros(N)
    Z[UNIV] = np.nan_to_num(combine(m, v))
    return Z
