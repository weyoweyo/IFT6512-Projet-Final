"""Inputs of one weekly decision and the first-stage block shared by every model.

First stage (spec 11 §4, spec 12 §4), all variables >= 0:

    x+ - x- = x0 + u+ - u-              (5)
    B+ x+ + B- x- <= 1 + zeta0          (6a)   with M0 * 1'zeta0 in the objective (D11)
    x+ + x- <= xbar_eff,  u+ + u- <= vbar   (6b)
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from spmm.limits import N_ROWS, Limits
from spmm.models.build import ModelBuilder

N_INST = 30


@dataclass
class WeekInputs:
    """Everything a method needs at one decision day (fractions of NAV)."""

    x0: np.ndarray  # (30,) current book
    alpha: np.ndarray  # (30,) expected weekly excess return
    limits: Limits
    c: np.ndarray  # (30,) cost per unit traded
    f: np.ndarray  # (30,) weekly short-ETF fee per unit held
    M: float  # penalty per unit of remaining breach after the shock
    M0: float  # penalty per unit of today's slack
    Sigma: np.ndarray | None = None  # (30, 30) weekly covariance (B1, B3)
    holdings: np.ndarray | None = None  # (5, 30) sleeve portfolios (B1)
    vbar_today: np.ndarray | None = None  # cap on today's trades if it differs from vbar (tests)
    meta: dict = field(default_factory=dict)

    @property
    def xbar_eff(self) -> np.ndarray:
        return self.limits.xbar_eff(self.x0)

    @property
    def trade_cap(self) -> np.ndarray:
        """Cap on today's trades in (6b): vbar unless overridden."""
        return self.limits.vbar if self.vbar_today is None else self.vbar_today

    def box(self) -> tuple[np.ndarray, np.ndarray]:
        """Positions reachable this week under (5) and (6b)."""
        xe = self.xbar_eff
        return np.maximum(-xe, self.x0 - self.trade_cap), np.minimum(xe, self.x0 + self.trade_cap)


@dataclass
class FirstStage:
    up: np.ndarray
    um: np.ndarray
    xp: np.ndarray
    xm: np.ndarray
    zeta0: np.ndarray


def add_first_stage(lp: ModelBuilder, inp: WeekInputs, trade_cost: bool) -> FirstStage:
    """Variables and rows (5), (6a), (6b). If ``trade_cost``, c'(u+ + u-) + f'x- go in the objective."""
    n = N_INST
    c = inp.c if trade_cost else 0.0
    f = inp.f if trade_cost else 0.0
    up = lp.add_vars("u_plus", n, 0.0, cost=c)
    um = lp.add_vars("u_minus", n, 0.0, cost=c)
    xp = lp.add_vars("x_plus", n, 0.0, cost=0.0)
    xm = lp.add_vars("x_minus", n, 0.0, cost=f)
    z0 = lp.add_vars("zeta0", N_ROWS, 0.0, cost=inp.M0)
    eye = np.eye(n)
    r5 = lp.add_rows("(5) balance", n, lo=inp.x0, hi=inp.x0)
    lp.add_block(r5, xp, eye)
    lp.add_block(r5, xm, -eye)
    lp.add_block(r5, up, -eye)
    lp.add_block(r5, um, eye)
    r6a = lp.add_rows("(6a) limits today", N_ROWS, hi=1.0)
    lp.add_block(r6a, xp, inp.limits.Bp)
    lp.add_block(r6a, xm, inp.limits.Bm)
    lp.add_block(r6a, z0, -np.eye(N_ROWS))
    r6x = lp.add_rows("(6b) position caps", n, hi=inp.xbar_eff)
    lp.add_block(r6x, xp, eye)
    lp.add_block(r6x, xm, eye)
    r6u = lp.add_rows("(6b) trade caps", n, hi=inp.trade_cap)
    lp.add_block(r6u, up, eye)
    lp.add_block(r6u, um, eye)
    return FirstStage(up, um, xp, xm, z0)


def split(x: np.ndarray, x0: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Netted decomposition (u+, u-, x+, x-) of a book x reached from x0."""
    return np.maximum(x - x0, 0), np.maximum(x0 - x, 0), np.maximum(x, 0), np.maximum(-x, 0)


def net(sol: np.ndarray, fs: FirstStage) -> tuple[np.ndarray, np.ndarray]:
    """Netted book x and trade u from a solution vector."""
    return sol[fs.xp] - sol[fs.xm], sol[fs.up] - sol[fs.um]


def fix_first_stage(lp_model, fs: FirstStage, x: np.ndarray, x0: np.ndarray):
    up, um, xp, xm = split(x, x0)
    m = lp_model
    for blk, val in (("u_plus", up), ("u_minus", um), ("x_plus", xp), ("x_minus", xm)):
        m = m.fix(blk, val)
    return m
