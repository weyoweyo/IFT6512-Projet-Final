"""TREND: time-series momentum at three speeds on 12 instruments (spec 05)."""

from __future__ import annotations

import numpy as np

from spmm.sleeves.common import risk_adjusted_return
from spmm.universe import UNIVERSE, N, idx

UNIV = idx(UNIVERSE["TREND"])


def normaliser(horizons=(21, 63, 252)) -> float:
    """Standard deviation of the average of the three statistics under the null."""
    h = list(horizons)
    k = len(h)
    s = k + 2 * sum(np.sqrt(min(h[a], h[b]) / max(h[a], h[b])) for a in range(k) for b in range(a + 1, k))
    return float(np.sqrt(s / k**2))


def score(
    cs: np.ndarray, t: int, horizons=(21, 63, 252), norm: float = 0.7981, clip: float = 2.0
) -> np.ndarray:
    """Z = clip((m_21 + m_63 + m_252) / (3 * 0.7981), -2, 2); 0 if a look-back is missing."""
    m = sum(risk_adjusted_return(cs, t, 0, h) for h in horizons)
    z = np.clip(m / (len(horizons) * norm), -clip, clip)
    Z = np.zeros(N)
    Z[UNIV] = np.nan_to_num(z[UNIV])
    return Z
