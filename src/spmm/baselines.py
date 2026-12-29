"""Baseline B1 and the forced-trade measurement (spec 14 §4, §6). B2 is the mean-value LP
(``models.twostage.mean_value``) and B3 the mean-variance QP (``models.meanvar``).

B1, equal risk across the five sleeves:

    x_raw = sum_k h^k                                   (each sleeve at 10% volatility)
    x1    = x_raw (0.10/sqrt 52) / sqrt(x_raw' Sigma x_raw)
    x2_i  = clip(x1_i, +-xbar_i)                        (position caps)
    x3    = x2 / max{1, max_r usage_r(x2)}              (same cut for all positions)
    x*_i  = x0_i + clip(x3_i - x0_i, +-vbar_i)          (trade caps)
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from spmm.models.build import ModelBuilder
from spmm.models.common import WeekInputs, add_first_stage
from spmm.models.solve import solve_lp


@dataclass
class B1Steps:
    x_raw: np.ndarray
    x1: np.ndarray
    x2: np.ndarray
    x3: np.ndarray
    x: np.ndarray
    vol_scale: float
    cut: float


def b1(inp: WeekInputs, vol_target: float = 0.10) -> B1Steps:
    if inp.holdings is None or inp.Sigma is None:
        raise ValueError("B1 needs the sleeve holdings and the weekly covariance")
    x_raw = inp.holdings.sum(axis=0)
    s = float(np.sqrt(max(x_raw @ inp.Sigma @ x_raw, 0.0)))
    scale = (vol_target / np.sqrt(52.0)) / s if s > 0 else 0.0
    x1 = x_raw * scale
    xbar = inp.limits.xbar
    x2 = np.clip(x1, -xbar, xbar)
    cut = max(1.0, float(inp.limits.usage(x2).max()))
    x3 = x2 / cut
    x = inp.x0 + np.clip(x3 - inp.x0, -inp.limits.vbar, inp.limits.vbar)
    return B1Steps(x_raw, x1, x2, x3, x, scale, cut)


@dataclass
class ForcedTrade:
    turnover: float  # sum_i |u_i|, fraction of NAV
    cost: float  # c'|u|, fraction of NAV
    slack: float  # 1'zeta0 left after the trade


def forced_trade(inp: WeekInputs) -> ForcedTrade:
    """min c'(u+ + u-) + M0 1'zeta0 s.t. (5), (6a), (6b): the cheapest move back inside the limits."""
    lp = ModelBuilder()
    fs = add_first_stage(lp, inp, trade_cost=True)
    lp.set_cost(fs.xm, 0.0)
    res = solve_lp(lp.build())
    u = res.x[fs.up] + res.x[fs.um]
    return ForcedTrade(turnover=float(u.sum()), cost=float(inp.c @ u), slack=float(res.x[fs.zeta0].sum()))
