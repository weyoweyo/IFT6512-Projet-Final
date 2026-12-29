"""Trading costs (spec 10 §6-7, D12).

* :func:`optimization_costs` - linear cost per unit traded used inside the models.
* :func:`realized_cost` - square-root impact on the actual trade, charged by the backtest.
"""

from __future__ import annotations

import numpy as np

from spmm.market import Market
from spmm.universe import IS_ETF, IS_FUT


def spread_and_fee(market: Market, d: int) -> tuple[np.ndarray, np.ndarray]:
    """Half-spread and fee per unit of notional at day position d."""
    cfg = market.cfg.costs
    inst = market.inst
    p = market.panel
    pq = np.where(np.isfinite(p.p_quote[d]) & (p.p_quote[d] > 0), p.p_quote[d], np.nan)
    close = np.where(np.isfinite(p.close[d]) & (p.close[d] > 0), p.close[d], np.nan)
    hs = np.where(IS_ETF, np.fmax(inst["half_spread"], float(cfg.etf_tick) / pq), 0.5 * inst["tick"] / close)
    fee = np.where(
        IS_ETF,
        float(cfg.etf_fee_per_share) / pq,
        float(cfg.futures_fee_per_contract) / (inst["point_value"] * close),
    )
    mult = float(cfg.cost_multiplier)
    return np.nan_to_num(hs, nan=0.0) * mult, np.nan_to_num(fee, nan=0.0) * mult


def optimization_costs(market: Market, t: int, nav: float) -> tuple[np.ndarray, np.ndarray]:
    """(c, f): cost per unit traded and weekly short-ETF fee per unit held (spec 10 §6).

    c = half-spread + fee + k * sig_{t+1} * sqrt(min(0.01 NAV/ADV, 0.10)).
    """
    cfg = market.cfg.costs
    hs, fee = spread_and_fee(market, t)
    sig = np.nan_to_num(market.risk.sig_next[t])
    adv = market.adv[t]
    with np.errstate(divide="ignore", invalid="ignore"):
        share = np.where(adv > 0, float(cfg.allowance_trade_share_of_nav) * nav / adv, np.inf)
    share = np.minimum(np.nan_to_num(share, nan=np.inf), float(cfg.allowance_cap_adv_share))
    imp = float(cfg.impact_k) * sig * np.sqrt(share) * float(cfg.cost_multiplier)
    c = hs + fee + imp
    f = np.where(IS_ETF, float(cfg.short_fee_annual) / 52.0, 0.0) * float(cfg.cost_multiplier)
    return c, f


def daily_short_fee(market: Market, notional: np.ndarray) -> float:
    """Dollar fee for one day on short ETF positions: (0.5%/252) |N| (spec 14 §3)."""
    cfg = market.cfg.costs
    short = IS_ETF & (notional < 0)
    return (
        float(cfg.short_fee_annual)
        / 252.0
        * float(np.abs(notional[short]).sum())
        * float(cfg.cost_multiplier)
    )


def realized_cost(market: Market, d: int, trade: np.ndarray, nav: float) -> np.ndarray:
    """Dollar cost of a trade (fractions of NAV) executed at day position d (spec 10 §7).

    cost_i = |D_i| NAV (hs + fee + k sig_d sqrt(|D_i| NAV / ADV_d)).
    """
    cfg = market.cfg.costs
    hs, fee = spread_and_fee(market, d)
    sig = np.nan_to_num(market.risk.sig[d])
    return trade_cost(
        np.abs(trade) * nav, hs + fee, float(cfg.impact_k) * float(cfg.cost_multiplier), sig, market.adv[d]
    )


def trade_cost(
    dollars: np.ndarray, linear: np.ndarray, k: float, sig: np.ndarray, adv: np.ndarray
) -> np.ndarray:
    """Dollar cost dollars * (linear + k sig sqrt(dollars / ADV)); no impact where ADV is 0."""
    dollars = np.asarray(dollars, float)
    adv = np.asarray(adv, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        part = np.where(adv > 0, dollars / adv, 0.0)
    return dollars * (linear + k * sig * np.sqrt(np.nan_to_num(part)))


def realized_cost_parts(market: Market, d: int, trade: np.ndarray, nav: float) -> dict[str, float]:
    """Dollar cost split into spread and fees, and impact."""
    cfg = market.cfg.costs
    hs, fee = spread_and_fee(market, d)
    dollars = np.abs(trade) * nav
    total = realized_cost(market, d, trade, nav)
    sf = dollars * (hs + fee)
    return {"spread_fee": float(sf.sum()), "impact": float((total - sf).sum()), "k": float(cfg.impact_k)}


def roll_cost(market: Market, d: int, notional: np.ndarray) -> float:
    """Dollar cost of rolling futures held on an anchor day: |N| (hs + 2 fee)."""
    hs, fee = spread_and_fee(market, d)
    on_anchor = market.panel.roll_anchor[d] & IS_FUT
    return float(np.sum(np.abs(notional[on_anchor]) * (hs[on_anchor] + 2 * fee[on_anchor])))
