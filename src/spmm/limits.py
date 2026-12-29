"""The 24 limits, liquidity caps and the per-instrument risk cap (spec 10 §1-4).

A book x = x+ - x- (fractions of NAV) is allowed today when B+ x+ + B- x- <= 1.
Each row is divided by its cap, so ``usage`` is directly the share of each limit used.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from spmm.market import Market
from spmm.universe import CLASS_COMMODITY, CLASS_EQUITY, CLASS_TREASURY, CURRENCIES, CURRENCY_OF, IX, N

N_ROWS = 24
ROW_LEVERAGE, ROW_CAPITAL = 0, 1


@dataclass(frozen=True)
class Limits:
    """Limit matrices and caps at one decision day."""

    Bp: np.ndarray  # (24, 30)
    Bm: np.ndarray  # (24, 30)
    vbar: np.ndarray  # (30,) trade cap, fraction of NAV
    xbar: np.ndarray  # (30,) position cap
    omega: np.ndarray  # (30,) risk weights
    leverage_cap: float  # L-bar of row 1

    def usage(self, x: np.ndarray) -> np.ndarray:
        """B+ x+ + B- x- for a netted book x."""
        return self.Bp @ np.maximum(x, 0.0) + self.Bm @ np.maximum(-x, 0.0)

    def xbar_eff(self, x0: np.ndarray) -> np.ndarray:
        """max(xbar, |x0| - vbar): a position above its cap is cut as fast as liquidity allows."""
        return np.maximum(self.xbar, np.abs(x0) - self.vbar)

    def box(self, x0: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Interval [lo, hi] of positions reachable this week under (5) and (6b)."""
        xe = self.xbar_eff(x0)
        return np.maximum(-xe, x0 - self.vbar), np.minimum(xe, x0 + self.vbar)

    @staticmethod
    def shock_vector(sigma: float | np.ndarray) -> np.ndarray:
        """1_sigma: 1/sigma in the leverage row and 1 elsewhere (spec 10 §2). Shape (..., 24)."""
        s = np.atleast_1d(np.asarray(sigma, float))
        out = np.ones(s.shape + (N_ROWS,))
        out[..., ROW_LEVERAGE] = 1.0 / s
        return out if np.ndim(sigma) else out[0]

    def with_leverage(self, cap: float) -> Limits:
        """Same limits with another leverage cap in row 1 (SP-MS, D15)."""
        Bp, Bm = self.Bp.copy(), self.Bm.copy()
        Bp[ROW_LEVERAGE] = self.omega / cap
        Bm[ROW_LEVERAGE] = self.omega / cap
        return replace(self, Bp=Bp, Bm=Bm, leverage_cap=float(cap))


def exposure_matrix(omega: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Net-exposure matrix A (11 x 30) and caps a-bar (spec 10 §2)."""
    A = np.zeros((11, N))
    for r, members in enumerate((CLASS_EQUITY, CLASS_TREASURY, CLASS_COMMODITY)):
        for t in members:
            A[r, IX[t]] = omega[IX[t]]
    for t, ccy in CURRENCY_OF.items():
        A[3 + CURRENCIES.index(ccy), IX[t]] = 1.0
    return A


def limit_matrices(
    omega: np.ndarray,
    m_long: np.ndarray,
    m_short: np.ndarray,
    leverage_cap: float,
    cash_cap: float,
    class_cap: float,
    currency_cap: float,
) -> tuple[np.ndarray, np.ndarray]:
    """B+ and B- (24 x 30): leverage, capital, then net exposures as +A/abar and -A/abar."""
    A = exposure_matrix(omega)
    abar = np.array([class_cap] * 3 + [currency_cap] * 8)
    An = A / abar[:, None]
    Bp = np.vstack([omega / leverage_cap, m_long / cash_cap, An, -An])
    Bm = np.vstack([omega / leverage_cap, m_short / cash_cap, -An, An])
    return Bp, Bm


def caps(
    adv: np.ndarray,
    nav: float,
    omega: np.ndarray,
    trade_share: float,
    position_multiple: float,
    risk_cap: float | None,
) -> tuple[np.ndarray, np.ndarray]:
    """(vbar, xbar): trade cap share*ADV/NAV, position cap multiple*vbar, at most risk_cap/omega.

    An instrument without a volatility yet (omega = 0) can be neither traded nor held.
    """
    adv = np.nan_to_num(adv, nan=0.0)
    vbar = trade_share * adv / nav
    xbar = position_multiple * vbar
    if risk_cap is not None:
        with np.errstate(divide="ignore"):
            xbar = np.minimum(xbar, np.where(omega > 0, risk_cap / omega, np.inf))
    return np.where(omega > 0, vbar, 0.0), np.where(omega > 0, xbar, 0.0)


def build_limits(market: Market, t: int, nav: float, leverage_cap: float | None = None) -> Limits:
    """Limits at decision-day position t for a fund of size ``nav`` (spec 10)."""
    cfg = market.cfg
    lim, liq = cfg.limits, cfg.liquidity
    omega = market.omega(t)
    cap = float(lim.leverage) if leverage_cap is None else float(leverage_cap)
    Bp, Bm = limit_matrices(
        omega,
        market.inst["m_long"],
        market.inst["m_short"],
        cap,
        1.0 - float(lim.c_min),
        float(lim.class_cap),
        float(lim.currency_cap),
    )
    vbar, xbar = caps(
        market.adv[t],
        nav,
        omega,
        float(liq.trade_share),
        float(liq.position_multiple),
        float(liq.risk_cap) if liq.risk_cap_enabled else None,
    )
    return Limits(Bp=Bp, Bm=Bm, vbar=vbar, xbar=xbar, omega=omega, leverage_cap=cap)
