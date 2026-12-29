"""Tools shared by the five sleeves (spec 03 §1-2)."""

from __future__ import annotations

from statistics import NormalDist

import numpy as np
from scipy.stats import rankdata

_ND = NormalDist()


def grank(x: np.ndarray) -> np.ndarray:
    """Gaussian rank score Phi^-1((r - 0.5)/m), ties at the average rank.

    Missing inputs give a missing score; with fewer than two valid values every
    score is missing (later set to 0). Inputs are rounded to 12 decimals first, so that
    values equal up to floating-point error tie (spec 07 case 4: exactly opposite ranks
    average to 0 and every score is 0).
    """
    x = np.round(np.asarray(x, float), 12)
    out = np.full(x.shape, np.nan)
    ok = ~np.isnan(x)
    m = int(ok.sum())
    if m < 2:
        return out
    ranks = rankdata(x[ok], method="average")
    out[ok] = [_ND.inv_cdf((r - 0.5) / m) for r in ranks]
    return out


def risk_adjusted_return(cs: np.ndarray, t: int, a: int, b: int) -> np.ndarray:
    """rho_i(a, b) = (cs_{t-a} - cs_{t-b}) / sqrt(b - a); NaN if a lag is not available."""
    if t - b < 0:
        return np.full(cs.shape[1], np.nan)
    return (cs[t - a] - cs[t - b]) / np.sqrt(b - a)


def sleeve_holdings(Z: np.ndarray, sigma_ann: np.ndarray, C: np.ndarray, vol: float = 0.10) -> np.ndarray:
    """h_i = vol * Z_i / (sigma_ann_i * sqrt(Z'CZ)); 0 when Z'CZ = 0 (spec 03 §2).

    The ex-ante volatility sqrt(52 h' Sigma h) is exactly ``vol``.
    """
    z = np.nan_to_num(Z)
    q = float(z @ C @ z)
    if q <= 0:
        return np.zeros_like(z)
    with np.errstate(divide="ignore", invalid="ignore"):
        h = np.where(sigma_ann > 0, vol * z / (sigma_ann * np.sqrt(q)), 0.0)
    return h


def risk_budget(
    C: np.ndarray, b: np.ndarray, tol: float = 1e-10, max_sweeps: int = 500
) -> tuple[np.ndarray, int]:
    """Solve y_i (C y)_i = b_i, y > 0, by cyclic coordinate updates (spec 04).

    Each update minimises 1/2 y'Cy - sum b_i ln y_i in one coordinate:
    y_i <- (-a_i + sqrt(a_i^2 + 4 C_ii b_i)) / (2 C_ii), a_i = sum_{j != i} C_ij y_j.
    Returns (y, sweeps used).
    """
    y = np.sqrt(b / np.diag(C))
    for sweep in range(1, max_sweeps + 1):
        change = 0.0
        for i in range(len(y)):
            cii = C[i, i]
            a = C[i] @ y - cii * y[i]
            new = (-a + np.sqrt(a * a + 4 * cii * b[i])) / (2 * cii)
            change = max(change, abs(new - y[i]))
            y[i] = new
        if change < tol:
            return y, sweep
    return y, max_sweeps
