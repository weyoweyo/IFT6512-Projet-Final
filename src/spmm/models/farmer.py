"""The farmer problem of Birge and Louveaux (2011, ch. 1): the test case of the extensive
form, progressive hedging and SDDP (spec 13 test 2).

500 acres; planting cost 150, 230, 260 per acre (wheat, corn, beets); yields 2.5, 3,
20 t/acre times 1.2, 1.0 or 0.8 with probability 1/3; 200 t of wheat and 240 t of
corn needed; purchase prices 238 and 210; selling prices 170 and 150; beets sell at 36
up to 6,000 t and at 10 above. RP = -108,390 at (170, 80, 250); WS = -115,406;
EEV = -107,240. (Numbers from memory of the book: check against the source before
citing them in the report.)
"""

from __future__ import annotations

import numpy as np

from spmm.models.build import Model, ModelBuilder
from spmm.models.ph import ScenarioLP
from spmm.models.sddp import StageLP
from spmm.models.solve import solve_lp

LAND = 500.0
PLANT = np.array([150.0, 230.0, 260.0])
YIELD = np.array([2.5, 3.0, 20.0])
FACTORS = np.array([1.2, 1.0, 0.8])
PROBS = np.full(3, 1 / 3)
NEED = np.array([200.0, 240.0])
BUY = np.array([238.0, 210.0])
SELL = np.array([170.0, 150.0])
BEET_HI, BEET_LO, QUOTA = 36.0, 10.0, 6000.0

RP, WS, EEV = -108_390.0, -115_406.0, -107_240.0
PLAN = np.array([170.0, 80.0, 250.0])


def _second_stage(lp: ModelBuilder, x: np.ndarray | None, f: float, weight: float = 1.0):
    """Purchases y, sales w, beets w_b1 <= 6000 and w_b2. If x is None the rows' right-hand
    sides carry the yield term (stage form); otherwise x are column ids of the plan."""
    y = lp.add_vars("buy", 2, 0.0, cost=weight * BUY)
    w = lp.add_vars("sell", 2, 0.0, cost=-weight * SELL)
    b = lp.add_vars("beets", 2, 0.0, [QUOTA, np.inf], cost=-weight * np.array([BEET_HI, BEET_LO]))
    rows = []
    for k in range(2):  # yield_k f x_k + y_k - w_k >= need_k
        r = lp.add_rows(f"need {k}", 1, lo=NEED[k])
        lp.add_entries(np.repeat(r, 2), np.r_[y[k], w[k]], [1.0, -1.0])
        if x is not None:
            lp.add_entries(r, x[[k]], [YIELD[k] * f])
        rows.append(r[0])
    r = lp.add_rows("beets", 1, hi=0.0)  # w_b1 + w_b2 <= 20 f x_b
    lp.add_entries(np.repeat(r, 2), b, [1.0, 1.0])
    if x is not None:
        lp.add_entries(r, x[[2]], [-YIELD[2] * f])
    rows.append(r[0])
    return np.array(rows)


def _first_stage(lp: ModelBuilder, weight: float = 1.0) -> np.ndarray:
    x = lp.add_vars("plant", 3, 0.0, cost=weight * PLANT)
    r = lp.add_rows("land", 1, hi=LAND)
    lp.add_block(r, x, np.ones((1, 3)))
    return x


def extensive_form(factors: np.ndarray = FACTORS, probs: np.ndarray = PROBS) -> tuple[Model, np.ndarray]:
    lp = ModelBuilder()
    x = _first_stage(lp)
    for f, p in zip(factors, probs, strict=True):
        _second_stage(lp, x, f, p)
    return lp.build(), x


def solve_extensive(factors: np.ndarray = FACTORS, probs: np.ndarray = PROBS) -> tuple[float, np.ndarray]:
    model, x = extensive_form(factors, probs)
    res = solve_lp(model)
    return res.obj, res.x[x]


def scenario_problems() -> list[ScenarioLP]:
    out = []
    for f, p in zip(FACTORS, PROBS, strict=True):
        lp = ModelBuilder()
        x = _first_stage(lp)
        _second_stage(lp, x, f)
        out.append(ScenarioLP(model=lp.build(), prob=float(p), na_cols=x, na_keys=np.arange(3)))
    return out


def wait_and_see() -> float:
    return float(
        sum(
            p * solve_extensive(np.array([f]), np.array([1.0]))[0]
            for f, p in zip(FACTORS, PROBS, strict=True)
        )
    )


def expected_value_solution() -> float:
    """EEV: the mean-yield plan evaluated on the three scenarios."""
    _, xbar = solve_extensive(np.array([1.0]), np.array([1.0]))
    model, x = extensive_form()
    return solve_lp(model.fix("plant", xbar)).obj


class FarmerMarkov:
    """Two-stage farmer as an SDDP problem: one regime, state = the plan (3 numbers)."""

    H = 1
    root_regime = 0
    theta_lb = -1e7

    def outcomes(self, h: int, g: int):
        return [(s, float(PROBS[s]), 0) for s in range(3)]

    def stage(self, h: int, key) -> StageLP:
        lp = ModelBuilder()
        if h == 0:
            x = _first_stage(lp)
            theta = lp.add_vars("theta", 1, self.theta_lb, np.inf, cost=1.0)
            return StageLP(lp.build(), np.zeros(0, int), np.zeros((0, 0)), x, int(theta[0]))
        f = FACTORS[key]
        rows = _second_stage(lp, None, f)
        T = np.zeros((3, 3))
        T[0, 0] = -YIELD[0] * f  # need rows: y - w >= need - yield f x
        T[1, 1] = -YIELD[1] * f
        T[2, 2] = YIELD[2] * f  # beets: w_b1 + w_b2 <= yield f x
        return StageLP(lp.build(), rows, T, np.zeros(0, int), None)
