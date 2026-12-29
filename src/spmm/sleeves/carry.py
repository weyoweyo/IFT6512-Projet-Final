"""CARRY: carry-to-risk ranked within asset class (spec 06).

:func:`carry_table` computes the annual carry c_{i,d} of the 19 instruments for every
day at once (all inputs known at d); :func:`score` ranks carry-to-risk within the
three classes at one decision day.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from spmm.data.panel import svensson
from spmm.sleeves.common import grank
from spmm.universe import COUNTRY, EQUITY_MARKETS, IX, RATES_FUT, ZERO_MATURITY, N, idx

CLASSES = (EQUITY_MARKETS, RATES_FUT, ("GLD", "SLV", "USO", "UNG"))
_CLASS_IX = tuple(idx(c) for c in CLASSES)
ROLL_YIELD_FRONT = {"USO": "CL=F", "UNG": "NG=F"}


def treasury_carry(y_T: np.ndarray, y_h: np.ndarray, y_Tmh: np.ndarray, T: float, h: float) -> np.ndarray:
    """(y(T) - y(h)) + (T - h)(y(T) - y(T - h))/h: yield pick-up plus roll-down."""
    return (y_T - y_h) + (T - h) * (y_T - y_Tmh) / h


def roll_yield(log_etf_cum: pd.Series, front: pd.Series, window: int) -> pd.Series:
    """(L_t - L_{t-w}) - (ln F_t - ln F_{t-w}); non-positive prices are already removed."""
    lf = np.log(front.where(front > 0)).ffill()
    return (log_etf_cum - log_etf_cum.shift(window)) - (lf - lf.shift(window))


def carry_table(market) -> np.ndarray:
    """Annual carry c_{i,d} (T x 30); NaN outside the CARRY universe or before data exist."""
    cfg = market.cfg
    sl = cfg.sleeves
    p = market.panel
    dates = p.dates
    T = len(dates)
    aux = p.aux
    out = np.full((T, N), np.nan)
    rf = pd.Series(p.rf, index=dates)
    rf_ann = 252.0 * rf.rolling(int(sl.carry_rf_window)).mean()

    for t in COUNTRY:
        out[:, IX[t]] = (aux[f"dy|{t}"] - rf_ann).to_numpy()
    out[:, IX["ES=F"]] = (aux["dy|SPY"] - rf_ann).to_numpy()

    boj = market.static.boj
    r_jpy = boj.reindex(dates.union(boj.index)).ffill().reindex(dates)
    r_nkd = pd.Series(p.r[:, IX["NKD=F"]], index=dates)
    w = int(sl.carry_quanto_window)
    quanto = 252.0 * r_nkd.rolling(w).cov(aux["ewj_tr"] - r_nkd)
    out[:, IX["NKD=F"]] = (aux["dy|EWJ"] - r_jpy + quanto).to_numpy()

    lag = int(sl.carry_curve_lag)
    h = float(sl.carry_h)
    g = aux[[f"gsw|{c}" for c in ("BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2")]].copy()
    g.columns = ["BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2"]
    g = g.shift(lag)  # curve of day t - 5 (publication lag)
    for t in RATES_FUT:
        Tm = ZERO_MATURITY[t]
        c = treasury_carry(
            svensson(Tm, g).to_numpy(), svensson(h, g).to_numpy(), svensson(Tm - h, g).to_numpy(), Tm, h
        )
        out[:, IX[t]] = p.repair_beta[:, IX[t]] * c

    er = market.static.etf_costs["expense_ratio"]
    for t in ("GLD", "SLV"):
        out[:, IX[t]] = (-(rf_ann + float(er.loc[t]))).to_numpy()

    for etf, fut in ROLL_YIELD_FRONT.items():
        r = pd.Series(p.r[:, IX[etf]], index=dates)
        L = np.log1p(r.fillna(0.0)).cumsum().where(r.notna())
        out[:, IX[etf]] = roll_yield(L, aux[f"front|{fut}"], int(sl.carry_roll_window)).to_numpy()
    return out


def score(carry: np.ndarray, sigma_ann: np.ndarray) -> np.ndarray:
    """Z^CARRY: grank of carry-to-risk q = c / sigma_ann within each class."""
    with np.errstate(divide="ignore", invalid="ignore"):
        q = np.where(sigma_ann > 0, carry / sigma_ann, np.nan)
    Z = np.zeros(N)
    for members in _CLASS_IX:
        Z[members] = np.nan_to_num(grank(q[members]))
    return Z
