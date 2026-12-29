"""Baseline B3: mean-variance QP with the same first stage (spec 14 §5, IR §3.1).

    min  -alpha'(x+ - x-) + c'(u+ + u-) + f'x- + (lambda_mv/2) (x+ - x-)' Sigma (x+ - x-) + M0 1'zeta0
    s.t. (5), (6a), (6b)

Solved with Clarabel. Without limits the book is Sigma^-1 alpha / lambda_mv.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp

from spmm.models.build import ModelBuilder
from spmm.models.common import WeekInputs, add_first_stage, net
from spmm.models.solve import solve_model_qp


@dataclass
class MeanVarSolution:
    x: np.ndarray
    u: np.ndarray
    obj: float
    time: float
    ex_ante_vol: float  # weekly sqrt(x' Sigma x)


def solve(inp: WeekInputs, lam_mv: float) -> MeanVarSolution:
    if inp.Sigma is None:
        raise ValueError("B3 needs the weekly covariance in WeekInputs.Sigma")
    lp = ModelBuilder()
    fs = add_first_stage(lp, inp, trade_cost=True)
    lp.set_cost(fs.xp, -inp.alpha)
    lp.set_cost(fs.xm, inp.alpha + inp.f)
    model = lp.build()
    n = model.shape[1]
    # quadratic form on x = x+ - x-:  [x+; x-]' [S -S; -S S] [x+; x-]
    S = lam_mv * np.asarray(inp.Sigma)
    blk = sp.coo_matrix(np.block([[S, -S], [-S, S]]))
    cols = np.concatenate([fs.xp, fs.xm])
    P = sp.csc_matrix((blk.data, (cols[blk.row], cols[blk.col])), shape=(n, n))
    res = solve_model_qp(model, P)
    x, u = net(res.x, fs)
    vol = float(np.sqrt(max(x @ inp.Sigma @ x, 0.0)))
    return MeanVarSolution(x=x, u=u, obj=res.obj, time=res.time, ex_ante_vol=vol)
