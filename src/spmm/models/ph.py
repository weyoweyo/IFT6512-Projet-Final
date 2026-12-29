"""Progressive hedging with fixed or adaptive penalty (spec 13 §5; Rockafellar and Wets 1991;
Zehtabian and Bastin 2016).

Generic: a problem is a list of scenario LPs, each with a probability and the
columns of its non-anticipative (NA) entries. Entries that share a key must be equal
across scenarios (one key per node variable).

    Step 0  X_s^0 = argmin f_s over X_s (no NA); Xhat^0 by averaging; pi^0 = 0.
    Step 1  X_s^{k+1} = argmin f_s(X) + pi_s^k'(X^na - Xhat_s^k) + (rho^k/2)||X^na - Xhat_s^k||^2
    Step 2  Xhat^{k+1} = probability-weighted average per key
    Step 3  pi_s^{k+1} = pi_s^k + rho^k (X_s^{na,k+1} - Xhat_s^{k+1});  choose rho^{k+1}
    Step 4  stop when sqrt(E||X^{na,k+1} - Xhat^k||^2 / max{1, E||Xhat^k||^2}) <= tol

All path QPs of one iteration are solved together as one block-diagonal QP (Clarabel):
the sum of separable problems has the same minimizers. The scenario objectives are
not weighted by p_s inside it (the expectation form: p_s drops out of each subproblem).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import scipy.sparse as sp

from spmm.models.build import Model
from spmm.models.solve import QPForm, SolverError, solve_lp

CONVERGED, WRONG, LIMIT, INFEASIBLE = "Converged", "Wrong", "Limit", "Infeasible"


@dataclass
class ScenarioLP:
    model: Model
    prob: float
    na_cols: np.ndarray  # columns of the NA entries in this scenario's model
    na_keys: np.ndarray  # global key of each NA entry


@dataclass(frozen=True)
class AdaptiveParams:
    """Constants of the adaptive rule [CN 06 §7; ZB16]."""

    gamma1: float = 1e-5
    gamma2: float = 0.01
    gamma3: float = 0.25
    sigma: float = 1e-5
    alpha: float = 0.95
    theta: float = 1.09
    nu: float = 0.1
    beta: float = 1.1
    eta: float = 1.25

    @classmethod
    def from_config(cls, ph) -> AdaptiveParams:
        return cls(
            *(
                float(ph[k])
                for k in ("gamma1", "gamma2", "gamma3", "sigma", "alpha", "theta", "nu", "beta", "eta")
            )
        )


@dataclass
class PHResult:
    status: str
    iterations: int
    time: float
    objective: float  # sum_s p_s f_s(X_s) at termination
    gap: float  # objective - v_star (nan if v_star is unknown)
    rho0: float
    xhat: dict[int, float]  # key -> average at termination
    history: pd.DataFrame = field(repr=False)


def initial_penalty(f0: float, sq0: float, zeta: float) -> float:
    """rho^0(zeta) = max{1, 2 zeta |E f_s(X^0)|} / max{1, E||X^{na,0} - Xhat^0||^2}  (ZB16 eq. 9)."""
    return max(1.0, 2.0 * zeta * abs(f0)) / max(1.0, sq0)


def adaptive_update(
    rho: float,
    dP: float,
    dD: float,
    dD_prev: float | None,
    xhat_sq_new: float,
    xhat_sq_old: float,
    lagr: float,
    prm: AdaptiveParams,
) -> float:
    """The three-step rule of spec 13 §5 (ZB16 §3.2)."""
    rel_primal = dP / max(xhat_sq_new, xhat_sq_old, 1e-300)
    if rel_primal >= prm.gamma1 or rho * dD >= prm.sigma * lagr:
        if (dP - dD) / max(1.0, dD) > prm.gamma2:
            return prm.alpha * rho
        if (dD - dP) / max(1.0, dP) > prm.gamma3:
            return prm.theta * rho
        return rho
    if dD_prev is not None and dD > dD_prev:
        if dD_prev > 0 and (dD - dD_prev) / dD_prev > prm.nu:
            return prm.beta * rho
        return rho
    return prm.eta * rho


class ProgressiveHedging:
    def __init__(
        self,
        scenarios: list[ScenarioLP],
        tol: float = 1e-5,
        max_iter: int = 500,
        qp_tol: float = 1e-10,
        wrong_rel: float = 1e-3,
        wrong_floor: float = 1.0,
        na_floor: float = 1e-3,
    ) -> None:
        self.scen = scenarios
        self.tol, self.max_iter, self.wrong_rel, self.wrong_floor = tol, max_iter, wrong_rel, wrong_floor
        self.na_floor = na_floor
        sizes = np.array([s.model.shape[1] for s in scenarios])
        self.start = np.r_[0, np.cumsum(sizes)[:-1]]
        self.n = int(sizes.sum())
        models = [s.model for s in scenarios]
        self.joint = Model(
            c=np.concatenate([m.c for m in models]),
            A=sp.block_diag([m.A for m in models], format="csc"),
            rl=np.concatenate([m.rl for m in models]),
            ru=np.concatenate([m.ru for m in models]),
            cl=np.concatenate([m.cl for m in models]),
            cu=np.concatenate([m.cu for m in models]),
            integer=np.zeros(self.n, bool),
            offset=0.0,
        )
        self.offsets = np.array([m.offset for m in models])
        self.p = np.array([s.prob for s in scenarios])
        self.na = np.concatenate([st + s.na_cols for st, s in zip(self.start, scenarios, strict=True)])
        keys = np.concatenate([s.na_keys for s in scenarios])
        self.keys, self.key_of = np.unique(keys, return_inverse=True)
        self.p_e = np.concatenate([np.full(len(s.na_cols), s.prob) for s in scenarios])
        self.w_key = np.bincount(self.key_of, weights=self.p_e)
        self.scen_of_col = np.repeat(np.arange(len(scenarios)), sizes)
        self.qp = QPForm(self.joint, tol=qp_tol)

    # ---- helpers
    def average(self, X: np.ndarray) -> np.ndarray:
        """Xhat per NA entry: the probability-weighted average over the entries of its key."""
        k = np.bincount(self.key_of, weights=self.p_e * X[self.na]) / self.w_key
        return k[self.key_of]

    def f(self, X: np.ndarray) -> np.ndarray:
        """f_s(X_s) for every scenario."""
        return (
            np.bincount(self.scen_of_col, weights=self.joint.c * X, minlength=len(self.scen)) + self.offsets
        )

    def esq(self, v: np.ndarray) -> float:
        """E||v||^2 for a vector over NA entries."""
        return float(self.p_e @ (v * v))

    def initial(self) -> tuple[np.ndarray, np.ndarray, float, float]:
        X0 = solve_lp(self.joint).x
        xh0 = self.average(X0)
        f0 = float(self.p @ self.f(X0))
        sq0 = self.esq(X0[self.na] - xh0)
        return X0, xh0, f0, sq0

    def reference_penalty(self, zeta: float) -> float:
        _, _, f0, sq0 = self.initial()
        return initial_penalty(f0, sq0, zeta)

    # ---- the algorithm
    def run(
        self,
        rho0: float,
        adaptive: bool,
        v_star: float | None = None,
        params: AdaptiveParams = AdaptiveParams(),
        start=None,
    ) -> PHResult:
        t0 = time.perf_counter()
        X, xhat, f0, sq0 = start if start is not None else self.initial()
        pi = np.zeros(len(self.na))
        rho = float(rho0)
        order = np.sort(self.na)  # P is diagonal on the NA columns only
        P_of = lambda r: sp.csc_matrix((np.full(len(order), r), (order, order)), shape=(self.n, self.n))
        rows, dD_prev, status = [], None, None
        k = 0
        for k in range(1, self.max_iter + 1):
            q = self.joint.c.copy()
            q[self.na] += pi - rho * xhat
            try:
                if k == 1:
                    X = self.qp.solve(P_of(rho), q).x
                else:
                    X = self.qp.resolve(np.full(len(order), rho), q).x
            except SolverError:
                status = INFEASIBLE
                break
            xna = X[self.na]
            xhat_new = self.average(X)
            dP = self.esq(xhat_new - xhat)
            dD = self.esq(xna - xhat_new)
            sq_old, sq_new = self.esq(xhat), self.esq(xhat_new)
            crit = np.sqrt(self.esq(xna - xhat) / max(1.0, sq_old))
            fs = self.f(X)
            obj = float(self.p @ fs)
            lagr = obj + float(self.p_e @ (pi * (xna - xhat)))
            pi = pi + rho * (xna - xhat_new)
            rows.append({"iter": k, "rho": rho, "dP": dP, "dD": dD, "crit": crit, "objective": obj})
            xhat = xhat_new
            if crit <= self.tol:
                status = CONVERGED
                break
            if adaptive:
                rho = adaptive_update(rho, dP, dD, dD_prev, sq_new, sq_old, lagr, params)
            dD_prev = dD
        obj = float(self.p @ self.f(X))
        if status is None:
            na_viol = np.sqrt(self.esq(X[self.na] - xhat) / max(1.0, self.esq(xhat)))
            status = LIMIT if na_viol <= self.na_floor else INFEASIBLE
        gap = float("nan") if v_star is None else obj - v_star
        if status == CONVERGED and v_star is not None:
            if abs(gap) > self.wrong_rel * max(self.wrong_floor, abs(v_star)):
                status = WRONG
        kvals = np.bincount(self.key_of, weights=self.p_e * xhat) / self.w_key
        return PHResult(
            status=status,
            iterations=k,
            time=time.perf_counter() - t0,
            objective=obj,
            gap=gap,
            rho0=float(rho0),
            xhat=dict(zip(self.keys.tolist(), kvals.tolist(), strict=True)),
            history=pd.DataFrame(rows),
        )


def extensive_with_na(scenarios: list[ScenarioLP]) -> Model:
    """Scenario form with explicit NA rows (each entry equals the first entry of its key)."""
    ph = ProgressiveHedging.__new__(ProgressiveHedging)
    sizes = np.array([s.model.shape[1] for s in scenarios])
    start = np.r_[0, np.cumsum(sizes)[:-1]]
    models = [s.model for s in scenarios]
    c = np.concatenate([s.prob * s.model.c for s in scenarios])
    na = np.concatenate([st + s.na_cols for st, s in zip(start, scenarios, strict=True)])
    keys = np.concatenate([s.na_keys for s in scenarios])
    order = np.argsort(keys, kind="stable")
    ks, cols = keys[order], na[order]
    same = ks[1:] == ks[:-1]
    first_of = np.maximum.accumulate(np.where(np.r_[True, ~same], np.arange(len(ks)), 0))
    a, b = cols[1:][same], cols[first_of[1:][same]]
    n = int(sizes.sum())
    m_na = len(a)
    A_na = sp.csc_matrix(
        (np.r_[np.ones(m_na), -np.ones(m_na)], (np.r_[np.arange(m_na), np.arange(m_na)], np.r_[a, b])),
        shape=(m_na, n),
    )
    del ph
    return Model(
        c=c,
        A=sp.vstack([sp.block_diag([m.A for m in models]), A_na], format="csc"),
        rl=np.concatenate([m.rl for m in models] + [np.zeros(m_na)]),
        ru=np.concatenate([m.ru for m in models] + [np.zeros(m_na)]),
        cl=np.concatenate([m.cl for m in models]),
        cu=np.concatenate([m.cu for m in models]),
        integer=np.zeros(n, bool),
        offset=float(sum(s.prob * s.model.offset for s in scenarios)),
    )
