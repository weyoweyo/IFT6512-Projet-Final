"""Model (i): chance-constrained portfolio (spec 11, IR eq. 3-9).

    min  c'(u+ + u-) + f'x- - rbar'(x+ - x-) + M0 1'zeta0
    s.t. first stage (5), (6a), (6b)
         Form A (MILP):  G_{s,j} <= Mbar_{s,j} delta_s  for all s, j;   sum_s p_s delta_s <= eps
         Form B (LP):    eta + (1/eps) sum_s p_s z_s <= zeta_cc;  G_{s,j} <= eta + z_s

with V_s = 1 + r_s'(x+ - x-) - c'(u+ + u-) - f'x- and
G_s = B+[(1 + r_s) o x+] + B-[(1 + r_s) o x-] - V_s 1_sigma_s.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

from spmm.limits import N_ROWS, Limits
from spmm.models.build import ModelBuilder
from spmm.models.common import N_INST, FirstStage, WeekInputs, add_first_stage, net
from spmm.models.solve import SolverError, solve_lp
from spmm.scenarios import ScenarioSet

log = logging.getLogger(__name__)


@dataclass
class ChanceSolution:
    x: np.ndarray
    u: np.ndarray
    obj: float
    time: float
    form: str
    status: str
    gap: float
    in_sample_breach: float
    given_up: int
    binding: np.ndarray


def breach_matrix(x: np.ndarray, inp: WeekInputs, scen: ScenarioSet) -> np.ndarray:
    """G_{s,j} for a netted book x (S x 24)."""
    lim = inp.limits
    up, um = np.maximum(x - inp.x0, 0), np.maximum(inp.x0 - x, 0)
    V = 1.0 + scen.R @ x - inp.c @ (up + um) - inp.f @ np.maximum(-x, 0)
    G = (np.maximum(x, 0) * (1 + scen.R)) @ lim.Bp.T + (np.maximum(-x, 0) * (1 + scen.R)) @ lim.Bm.T
    return G - Limits.shock_vector(scen.sigma) * V[:, None]


def breach_probability(x: np.ndarray, inp: WeekInputs, scen: ScenarioSet, tol: float = 1e-9) -> float:
    """sum_s p_s 1{max_j G_{s,j} > tol}; on the full pool this is the out-of-sample rate."""
    return float(scen.p @ (breach_matrix(x, inp, scen).max(axis=1) > tol))


def big_m(inp: WeekInputs, scen: ScenarioSet) -> np.ndarray:
    """Mbar_{s,j} = -(1_sigma)_j + sum_i max over {lo, hi, 0, x0} of g_{s,j,i} (spec 11 §4)."""
    lim = inp.limits
    lo, hi = inp.box()
    cand = np.stack([lo, hi, np.clip(0.0, lo, hi), np.clip(inp.x0, lo, hi)], axis=1)  # (30, 4)
    xp, xm = np.maximum(cand, 0), np.maximum(-cand, 0)
    shock = Limits.shock_vector(scen.sigma)  # (S, 24)
    one_r = 1 + scen.R  # (S, 30)
    # first part: B+_{ji}(1+r_si) x+ + B-_{ji}(1+r_si) x-  -> (S, 24, 30, 4)
    part1 = (lim.Bp[None, :, :, None] * xp[None, None] + lim.Bm[None, :, :, None] * xm[None, None]) * one_r[
        :, None, :, None
    ]
    lin = (
        scen.R[:, :, None] * cand[None]
        - inp.c[None, :, None] * np.abs(cand - inp.x0[:, None])[None]
        - inp.f[None, :, None] * xm[None]
    )
    g = part1 - shock[:, :, None, None] * lin[:, None, :, :]
    M = -shock + g.max(axis=3).sum(axis=2)
    return M + 1e-9 + 1e-7 * np.abs(M)


@dataclass
class _Blocks:
    fs: FirstStage
    V: np.ndarray
    delta: np.ndarray | None
    eta: np.ndarray | None
    z: np.ndarray | None
    zcc: np.ndarray | None


def build_model(inp: WeekInputs, scen: ScenarioSet, eps: float | None, form: str):
    """Form "A" (MILP), "B" (CVaR LP) or "plain" (no chance constraint)."""
    S, n, m = len(scen), N_INST, N_ROWS
    lp = ModelBuilder()
    fs = add_first_stage(lp, inp, trade_cost=True)
    rbar = scen.p @ scen.R
    lp.set_cost(fs.xp, -rbar)
    lp.set_cost(fs.xm, rbar + inp.f)
    if form == "plain":
        return lp.build(), _Blocks(fs, np.zeros(0, int), None, None, None, None)

    V = lp.add_vars("V", S, -np.inf, np.inf)
    rv = lp.add_rows("V definition", S, lo=1.0, hi=1.0)
    s_of_i = np.repeat(np.arange(S), n)
    i_of_s = np.tile(np.arange(n), S)
    rflat = scen.R.ravel()
    c, f = inp.c, inp.f
    lp.add_entries(rv, V, np.ones(S))
    lp.add_entries(rv[s_of_i], fs.xp[i_of_s], -rflat)
    lp.add_entries(rv[s_of_i], fs.xm[i_of_s], rflat + f[i_of_s])
    lp.add_entries(rv[s_of_i], fs.up[i_of_s], c[i_of_s])
    lp.add_entries(rv[s_of_i], fs.um[i_of_s], c[i_of_s])

    lim = inp.limits
    shock = Limits.shock_vector(scen.sigma)
    if form == "A":
        Mbar = big_m(inp, scen)
        keep = Mbar > 0
        delta = lp.add_vars("delta", S, 0.0, 1.0, integer=True)
        eta = z = zcc = None
    else:
        keep = np.ones((S, m), bool)
        delta = None
        eta = lp.add_vars("eta_tilde", 1, -np.inf, np.inf)
        z = lp.add_vars("z_tilde", S, 0.0)
        zcc = lp.add_vars("zeta_cc", 1, 0.0, cost=inp.M0)
    ss, jj = np.nonzero(keep)
    rows = lp.add_rows("(7) scenario limits", len(ss), hi=0.0)
    row_of = -np.ones((S, m), int)
    row_of[ss, jj] = rows
    for B, xv in ((lim.Bp, fs.xp), (lim.Bm, fs.xm)):
        jb, ib = np.nonzero(B)
        for s in range(S):
            r_s = row_of[s, jb]
            ok = r_s >= 0
            lp.add_entries(r_s[ok], xv[ib[ok]], B[jb[ok], ib[ok]] * (1 + scen.R[s, ib[ok]]))
    lp.add_entries(rows, V[ss], -shock[ss, jj])
    if form == "A":
        lp.add_entries(rows, delta[ss], -Mbar[ss, jj])
        r8 = lp.add_rows("(8) breach budget", 1, hi=eps)
        lp.add_entries(np.repeat(r8, S), delta, scen.p)
    else:
        lp.add_entries(rows, np.repeat(eta, len(ss)), -np.ones(len(ss)))
        lp.add_entries(rows, z[ss], -np.ones(len(ss)))
        r9 = lp.add_rows("(9) CVaR of the worst breach", 1, hi=0.0)
        lp.add_entries(r9, eta, [1.0])
        lp.add_entries(np.repeat(r9, S), z, scen.p / eps)
        lp.add_entries(r9, zcc, [-1.0])
    return lp.build(), _Blocks(fs, V, delta, eta, z, zcc)


def _finish(res, b: _Blocks, inp: WeekInputs, scen: ScenarioSet, form: str) -> ChanceSolution:
    x, u = net(res.x, b.fs)
    given = int(np.round(res.x[b.delta]).sum()) if b.delta is not None else 0
    used = inp.limits.usage(x)
    return ChanceSolution(
        x=x,
        u=u,
        obj=res.obj,
        time=res.time,
        form=form,
        status=res.status,
        gap=res.mip_gap,
        in_sample_breach=breach_probability(x, inp, scen),
        given_up=given,
        binding=np.flatnonzero(used > 1 - 1e-7),
    )


def solve_plain(inp: WeekInputs, scen: ScenarioSet) -> ChanceSolution:
    """The LP (4)-(6) without any scenario row."""
    model, b = build_model(inp, scen, None, "plain")
    return _finish(solve_lp(model), b, inp, scen, "plain")


def solve_form_b(inp: WeekInputs, scen: ScenarioSet, eps: float) -> ChanceSolution:
    model, b = build_model(inp, scen, eps, "B")
    return _finish(solve_lp(model), b, inp, scen, "B")


def solve_form_a(
    inp: WeekInputs,
    scen: ScenarioSet,
    eps: float,
    time_limit: float = 300.0,
    mip_gap: float = 1e-4,
    warm: ChanceSolution | None = None,
) -> ChanceSolution:
    """MILP; starts from the Form B book when given; falls back to Form B if nothing is found."""
    model, b = build_model(inp, scen, eps, "A")
    start = None
    if warm is not None:
        start = _start_vector(model, b, warm.x, inp, scen)
    try:
        res = solve_lp(model, time_limit=time_limit, mip_gap=mip_gap, start=start)
    except SolverError as exc:
        log.warning("Form A failed (%s); using Form B", exc)
        sol = warm if warm is not None else solve_form_b(inp, scen, eps)
        sol.form = "B-fallback"
        return sol
    return _finish(res, b, inp, scen, "A")


def _start_vector(model, b: _Blocks, x: np.ndarray, inp: WeekInputs, scen: ScenarioSet) -> np.ndarray:
    """A feasible point of Form A built from a book x (delta_s = 1 where scenario s breaches)."""
    v = np.zeros(model.shape[1])
    v[b.fs.up] = np.maximum(x - inp.x0, 0)
    v[b.fs.um] = np.maximum(inp.x0 - x, 0)
    v[b.fs.xp] = np.maximum(x, 0)
    v[b.fs.xm] = np.maximum(-x, 0)
    v[b.fs.zeta0] = np.maximum(inp.limits.usage(x) - 1, 0)
    v[b.V] = 1.0 + scen.R @ x - inp.c @ np.abs(x - inp.x0) - inp.f @ np.maximum(-x, 0)
    v[b.delta] = (breach_matrix(x, inp, scen).max(axis=1) > 0).astype(float)
    return v


def solve(
    inp: WeekInputs,
    scen: ScenarioSet,
    eps: float,
    form: str = "A",
    time_limit: float = 300.0,
    mip_gap: float = 1e-4,
) -> ChanceSolution:
    """Method CC: Form A started from Form B, or Form B alone."""
    fb = solve_form_b(inp, scen, eps)
    if form == "B":
        return fb
    return solve_form_a(inp, scen, eps, time_limit, mip_gap, warm=fb)
