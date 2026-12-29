"""Model (ii): two-stage CVaR model with forced trades as recourse (spec 12, IR eq. 10-15).

    min  sum_s p_s [l_s + M 1'zeta_s] + lambda [eta + sum_s p_s z_s / (1 - beta)] + M0 1'zeta0
    s.t. first stage (5), (6a), (6b)
         V_s = 1 + r_s'(x+ - x-) - c'(u+ + u-) - f'x-                          (NAV after the week)
         g_s+ - g_s- = (1 + r_s) o (x+ - x-) + v_s+ - v_s-                     (12)
         B+ g_s+ + B- g_s- <= V_s 1_sigma_s + zeta_s                           (13)
         v_s+ + v_s- <= vbar                                                   (14)
         z_s >= l_s - eta,   l_s = 1 - V_s + sigma_s c'(v_s+ + v_s-)           (15)

V_s is kept as one free variable per scenario: the rows (13) then reference one
number instead of the 120 first-stage entries, which keeps the matrix sparse.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from spmm.limits import N_ROWS, Limits
from spmm.models.build import Model, ModelBuilder
from spmm.models.common import N_INST, FirstStage, WeekInputs, add_first_stage, fix_first_stage, net, split
from spmm.models.solve import solve_lp
from spmm.scenarios import ScenarioSet, weighted_cvar


@dataclass
class TwoStageSolution:
    x: np.ndarray
    u: np.ndarray
    eta: float
    obj: float
    time: float
    parts: dict = field(default_factory=dict)
    loss: np.ndarray | None = None  # l_s at the optimum
    forced_share: float = 0.0  # share of scenario probability with a forced trade
    breach_share: float = 0.0  # share with zeta_s > 0
    binding: np.ndarray | None = None  # first-stage limit rows at their cap
    size: tuple[int, int] = (0, 0)


@dataclass
class _Blocks:
    fs: FirstStage
    eta: np.ndarray | None
    vp: np.ndarray
    vm: np.ndarray
    gp: np.ndarray
    gm: np.ndarray
    zs: np.ndarray
    V: np.ndarray
    z: np.ndarray | None


def build_model(
    inp: WeekInputs, scen: ScenarioSet, lam: float, beta: float, recourse: bool = True
) -> tuple[Model, _Blocks]:
    """Extensive form of the two-stage LP on a scenario set (spec 12 §4)."""
    S, n, m = len(scen), N_INST, N_ROWS
    p, R, sig = scen.p, scen.R, scen.sigma
    c, f = inp.c, inp.f
    lim: Limits = inp.limits
    lp = ModelBuilder()
    fs = add_first_stage(lp, inp, trade_cost=False)
    eta = lp.add_vars("eta", 1, -1.0, 1.0, cost=lam) if lam > 0 else None

    vub = np.tile(lim.vbar, S) if recourse else 0.0
    vp = lp.add_vars("v_plus", S * n, 0.0, vub, cost=np.outer(p * sig, c).ravel())
    vm = lp.add_vars("v_minus", S * n, 0.0, vub, cost=np.outer(p * sig, c).ravel())
    gp = lp.add_vars("g_plus", S * n, 0.0)
    gm = lp.add_vars("g_minus", S * n, 0.0)
    zs = lp.add_vars("zeta_s", S * m, 0.0, cost=np.repeat(p * inp.M, m))
    V = lp.add_vars("V", S, -np.inf, np.inf, cost=-p)
    z = lp.add_vars("z", S, 0.0, cost=lam * p / (1 - beta)) if lam > 0 else None
    lp.offset = 1.0  # sum_s p_s * 1 from l_s = 1 - V_s + ...

    s_of_i = np.repeat(np.arange(S), n)
    i_of_s = np.tile(np.arange(n), S)
    rflat = R.ravel()

    # V_s definition: V_s - r_s'x+ + (r_s + f)'x- + c'u+ + c'u- = 1
    rv = lp.add_rows("V definition", S, lo=1.0, hi=1.0)
    lp.add_entries(rv, V, np.ones(S))
    lp.add_entries(rv[s_of_i], fs.xp[i_of_s], -rflat)
    lp.add_entries(rv[s_of_i], fs.xm[i_of_s], rflat + f[i_of_s])
    lp.add_entries(rv[s_of_i], fs.up[i_of_s], c[i_of_s])
    lp.add_entries(rv[s_of_i], fs.um[i_of_s], c[i_of_s])

    # (12) balance after the shock
    r12 = lp.add_rows("(12) recourse balance", S * n, lo=0.0, hi=0.0)
    one = np.ones(S * n)
    lp.add_entries(r12, gp, one)
    lp.add_entries(r12, gm, -one)
    lp.add_entries(r12, fs.xp[i_of_s], -(1 + rflat))
    lp.add_entries(r12, fs.xm[i_of_s], 1 + rflat)
    lp.add_entries(r12, vp, -one)
    lp.add_entries(r12, vm, one)

    # (13) limits after the shock: B+ g+ + B- g- - 1_sigma V_s - zeta_s <= 0
    r13 = lp.add_rows("(13) limits after the shock", S * m, hi=0.0)
    for B, g in ((lim.Bp, gp), (lim.Bm, gm)):
        jj, ii = np.nonzero(B)
        ss = np.repeat(np.arange(S), len(jj))
        lp.add_entries(r13[ss * m + np.tile(jj, S)], g[ss * n + np.tile(ii, S)], np.tile(B[jj, ii], S))
    shock = Limits.shock_vector(sig)  # (S, 24)
    lp.add_entries(r13, V[np.repeat(np.arange(S), m)], -shock.ravel())
    lp.add_entries(r13, zs, -np.ones(S * m))

    # (14) forced-trade caps
    if recourse:
        r14 = lp.add_rows("(14) forced-trade caps", S * n, hi=np.tile(lim.vbar, S))
        lp.add_entries(r14, vp, one)
        lp.add_entries(r14, vm, one)

    # (15) z_s + eta + V_s - sigma_s c'(v+ + v-) >= 1
    if lam > 0:
        r15 = lp.add_rows("(15) CVaR", S, lo=1.0)
        lp.add_entries(r15, z, np.ones(S))
        lp.add_entries(r15, np.repeat(eta, S), np.ones(S))
        lp.add_entries(r15, V, np.ones(S))
        sc = -(sig[s_of_i] * c[i_of_s])
        lp.add_entries(r15[s_of_i], vp, sc)
        lp.add_entries(r15[s_of_i], vm, sc)

    return lp.build(), _Blocks(fs, eta, vp, vm, gp, gm, zs, V, z)


def _summarise(
    model: Model, b: _Blocks, res, inp: WeekInputs, scen: ScenarioSet, lam: float, beta: float
) -> TwoStageSolution:
    sol = res.x
    S, n = len(scen), N_INST
    x, u = net(sol, b.fs)
    V = sol[b.V]
    v = (sol[b.vp] + sol[b.vm]).reshape(S, n)
    forced_cost = scen.sigma * (v @ inp.c)
    loss = 1.0 - V + forced_cost
    zeta = sol[b.zs].reshape(S, N_ROWS).sum(1)
    p = scen.p
    eta = float(sol[b.eta][0]) if b.eta is not None else float("nan")
    cost_today = float(inp.c @ (sol[b.fs.up] + sol[b.fs.um]) + inp.f @ sol[b.fs.xm])
    parts = {
        "cost_today_bp": 1e4 * cost_today,
        "expected_return_bp": 1e4 * float(p @ (scen.R @ x)),
        "forced_cost_bp": 1e4 * float(p @ forced_cost),
        "breach_penalty_bp": 1e4 * inp.M * float(p @ zeta),
        "cvar_bp": 1e4 * weighted_cvar(loss, p, beta),
        "slack_today": float(sol[b.fs.zeta0].sum()),
    }
    used = inp.limits.usage(x)
    return TwoStageSolution(
        x=x,
        u=u,
        eta=eta,
        obj=res.obj,
        time=res.time,
        parts=parts,
        loss=loss,
        forced_share=float(p @ (v.sum(1) > 1e-9)),
        breach_share=float(p @ (zeta > 1e-9)),
        binding=np.flatnonzero(used > 1 - 1e-7),
        size=model.shape,
    )


def solve(
    inp: WeekInputs,
    scen: ScenarioSet,
    lam: float,
    beta: float = 0.95,
    recourse: bool = True,
    ipm_min: int = 1_000_000,
    tol: float = 1e-8,
) -> TwoStageSolution:
    """Solve the two-stage model; ``recourse=False`` is the static variant (vbar := 0 in (14))."""
    model, blocks = build_model(inp, scen, lam, beta, recourse)
    res = solve_lp(model, ipm=len(scen) >= ipm_min, tol=tol)
    return _summarise(model, blocks, res, inp, scen, lam, beta)


def mean_value(inp: WeekInputs, scen: ScenarioSet) -> TwoStageSolution:
    """MV: one scenario (r-bar, sigma-bar) with probability 1, lambda = 0 (baseline B2)."""
    rbar, sbar = scen.mean()
    one = ScenarioSet(R=rbar[None, :], sigma=np.array([sbar]), p=np.array([1.0]), days=np.array([-1]))
    return solve(inp, one, lam=0.0)


def evaluate(
    inp: WeekInputs, scen: ScenarioSet, x: np.ndarray, lam: float, beta: float = 0.95, exact: bool = False
) -> float:
    """Objective of a fixed first-stage book on a scenario set (spec 12 §6).

    ``exact=True`` gives F(x) (LP with the first stage fixed and eta free).
    Otherwise F~(x): recourse chosen scenario by scenario ignoring the CVaR weight,
    then the CVaR of the resulting losses. F~ = F when lambda = 0, F~ >= F otherwise.
    """
    up, um, xp, xm = split(x, inp.x0)
    zeta0 = np.maximum(inp.limits.usage(x) - 1.0, 0.0)
    if exact:
        model, b = build_model(inp, scen, lam, beta, True)
        model = fix_first_stage(model, b.fs, x, inp.x0)
        return solve_lp(model).obj
    V = 1.0 + scen.R @ x - inp.c @ (up + um) - inp.f @ xm
    loss, pen = recourse_losses(inp, scen, x, V)
    p = scen.p
    val = float(p @ (loss + pen)) + inp.M0 * float(zeta0.sum())
    if lam > 0:
        val += lam * weighted_cvar(loss, p, beta)
    return val


def recourse_losses(
    inp: WeekInputs, scen: ScenarioSet, x: np.ndarray, V: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Loss l_s and breach penalty M 1'zeta_s with the cheapest recourse in each scenario.

    Scenarios with no breach after the shock need no LP; the others are solved together
    as one block-separable LP (same optimum as solving them one by one).
    """
    S = len(scen)
    lim = inp.limits
    G = np.maximum(x, 0) * (1 + scen.R) @ lim.Bp.T + np.maximum(-x, 0) * (1 + scen.R) @ lim.Bm.T
    G = G - Limits.shock_vector(scen.sigma) * V[:, None]
    breached = np.flatnonzero(G.max(axis=1) > 1e-12)
    loss = 1.0 - V
    pen = np.zeros(S)
    if len(breached) == 0:
        return loss, pen
    sub = ScenarioSet(
        scen.R[breached], scen.sigma[breached], np.full(len(breached), 1.0), scen.days[breached]
    )
    lp = ModelBuilder()
    n, m, k = N_INST, N_ROWS, len(breached)
    vp = lp.add_vars("v_plus", k * n, 0.0, np.tile(lim.vbar, k), cost=np.outer(sub.sigma, inp.c).ravel())
    vm = lp.add_vars("v_minus", k * n, 0.0, np.tile(lim.vbar, k), cost=np.outer(sub.sigma, inp.c).ravel())
    gp = lp.add_vars("g_plus", k * n, 0.0)
    gm = lp.add_vars("g_minus", k * n, 0.0)
    zs = lp.add_vars("zeta_s", k * m, 0.0, cost=inp.M)
    held = ((1 + sub.R) * x).ravel()
    one = np.ones(k * n)
    r12 = lp.add_rows("(12)", k * n, lo=held, hi=held)
    lp.add_entries(r12, gp, one)
    lp.add_entries(r12, gm, -one)
    lp.add_entries(r12, vp, -one)
    lp.add_entries(r12, vm, one)
    rhs = (Limits.shock_vector(sub.sigma) * V[breached][:, None]).ravel()
    r13 = lp.add_rows("(13)", k * m, hi=rhs)
    for B, g in ((lim.Bp, gp), (lim.Bm, gm)):
        jj, ii = np.nonzero(B)
        ss = np.repeat(np.arange(k), len(jj))
        lp.add_entries(r13[ss * m + np.tile(jj, k)], g[ss * n + np.tile(ii, k)], np.tile(B[jj, ii], k))
    lp.add_entries(r13, zs, -np.ones(k * m))
    r14 = lp.add_rows("(14)", k * n, hi=np.tile(lim.vbar, k))
    lp.add_entries(r14, vp, one)
    lp.add_entries(r14, vm, one)
    sol = solve_lp(lp.build()).x
    v = (sol[vp] + sol[vm]).reshape(k, n)
    loss[breached] += sub.sigma * (v @ inp.c)
    pen[breached] = inp.M * sol[zs].reshape(k, m).sum(1)
    return loss, pen


@dataclass
class ValueOfInformation:
    RP: float
    EEV: float
    WS: float
    EV: float
    x_sp: np.ndarray
    x_mv: np.ndarray

    @property
    def VSS(self) -> float:
        return self.EEV - self.RP

    @property
    def EVPI(self) -> float:
        return self.RP - self.WS


def value_of_information(inp: WeekInputs, scen: ScenarioSet) -> ValueOfInformation:
    """RP, EEV, WS on one scenario set at lambda = 0 (spec 12 §7)."""
    rp = solve(inp, scen, lam=0.0)
    mv = mean_value(inp, scen)
    eev = evaluate(inp, scen, mv.x, lam=0.0)
    ws = 0.0
    for s in range(len(scen)):
        one = ScenarioSet(scen.R[s : s + 1], scen.sigma[s : s + 1], np.array([1.0]), scen.days[s : s + 1])
        ws += scen.p[s] * solve(inp, one, lam=0.0).obj
    return ValueOfInformation(RP=rp.obj, EEV=eev, WS=ws, EV=mv.obj, x_sp=rp.x, x_mv=mv.x)
