"""Model (iii): multistage allocation among five sleeves and cash (spec 13, IR eq. 16-20).

Units are basis points of today's wealth, W0 = 10,000 (D19). At node l:

    min  sum_{l leaf} p_l (W0 - W_l) + lambda_ms [eta + sum_{l leaf} p_l z_l / (1 - beta)]      (16)
    s.t. w_{k,l} = (1 + R_{k,l}) w_{k,pa(l)} + y+_{k,l} - y-_{k,l}                   k = 1..K   (17)
         w_{0,l} = (1 + R0) w_{0,pa(l)} - sum_k [(1 + kappa_k) y+_{k,l} - (1 - kappa_k) y-_{k,l}]  (18)
         sum_k gamma_k w_{k,l} <= Lbar W_l                                                        (19)
         z_l >= W0 - W_l - eta                                              l leaf              (20)

with W_l = sum_{k=0..K} w_{k,l}, cash w_0 free in sign, R_k = R^ex_k + R0, and at
the root w_{pa(0)} = W0 w_prev with zero returns.

This module builds three equivalent views of the same program: the node form
(extensive form, solved by HiGHS), one LP per path (progressive hedging) and one LP
per stage and outcome (SDDP).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from spmm.models.build import Model, ModelBuilder
from spmm.models.ph import ScenarioLP
from spmm.models.sddp import StageLP
from spmm.models.solve import solve_lp
from spmm.models.tree import ScenarioTree, TreeHistory


@dataclass(frozen=True)
class SleeveData:
    gamma: np.ndarray  # (K,) exposure per unit of capital
    kappa: np.ndarray  # (K,) transfer cost per unit of capital
    w_prev: np.ndarray  # (K + 1,) allocation before today's decision: [cash, sleeves], total 1
    lam: float  # lambda_ms
    beta: float = 0.95
    L: float = 4.0
    W0: float = 10_000.0

    @property
    def K(self) -> int:
        return len(self.gamma)

    @property
    def nv(self) -> int:
        """Variables per node: w (K + 1), y+ (K), y- (K)."""
        return 3 * self.K + 1


@dataclass
class MultistageSolution:
    obj: float  # in bp of W0 (cost, lower is better)
    w_root: np.ndarray  # (K + 1,) root allocation in units of W0: [cash, sleeves]
    time: float
    size: tuple[int, int]
    eta: float

    @property
    def a(self) -> np.ndarray:
        """Root allocation to each sleeve as a fraction of wealth."""
        return self.w_root[1:]


# ----------------------------------------------------------------------------- node form
def _node_rows(
    lp: ModelBuilder,
    d: SleeveData,
    w: np.ndarray,
    yp: np.ndarray,
    ym: np.ndarray,
    w_par: np.ndarray | None,
    growth: np.ndarray,
    rhs: np.ndarray,
) -> None:
    """Rows (17)-(19) for a group of nodes.

    w (n, K+1), yp/ym (n, K) are column ids; w_par (n, K+1) the parent's ids or None at
    the root; growth (n, K+1) the factors 1 + R; rhs (n, K+1) the constant terms.
    """
    n, K = yp.shape
    one = np.ones(n)
    for k in range(1, K + 1):  # (17)
        r = lp.add_rows(f"(17) sleeve {k}", n, lo=rhs[:, k], hi=rhs[:, k])
        lp.add_entries(r, w[:, k], one)
        lp.add_entries(r, yp[:, k - 1], -one)
        lp.add_entries(r, ym[:, k - 1], one)
        if w_par is not None:
            lp.add_entries(r, w_par[:, k], -growth[:, k])
    r = lp.add_rows("(18) cash", n, lo=rhs[:, 0], hi=rhs[:, 0])  # (18)
    lp.add_entries(r, w[:, 0], one)
    for k in range(K):
        lp.add_entries(r, yp[:, k], (1 + d.kappa[k]) * one)
        lp.add_entries(r, ym[:, k], -(1 - d.kappa[k]) * one)
    if w_par is not None:
        lp.add_entries(r, w_par[:, 0], -growth[:, 0])
    r = lp.add_rows("(19) leverage", n, hi=0.0)  # (19)
    lp.add_entries(r, w[:, 0], -d.L * one)
    for k in range(1, K + 1):
        lp.add_entries(r, w[:, k], (d.gamma[k - 1] - d.L) * one)


def _growth(tree: ScenarioTree, nodes: np.ndarray) -> np.ndarray:
    g = np.empty((len(nodes), tree.K + 1))
    g[:, 0] = 1 + tree.R0
    g[:, 1:] = 1 + tree.Rex[nodes] + tree.R0
    return g


def extensive_form(tree: ScenarioTree, d: SleeveData) -> tuple[Model, dict]:
    L, K = tree.n_nodes, tree.K
    lp = ModelBuilder()
    leaf = tree.stage == tree.H
    p = tree.p
    lb_w = np.tile(np.r_[-np.inf, np.zeros(K)], L)
    cost_w = np.zeros((L, K + 1))
    cost_w[leaf] = -p[leaf, None]
    w = lp.add_vars("w", L * (K + 1), lb_w, cost=cost_w.ravel()).reshape(L, K + 1)
    yp = lp.add_vars("y_plus", L * K, 0.0).reshape(L, K)
    ym = lp.add_vars("y_minus", L * K, 0.0).reshape(L, K)
    eta = lp.add_vars("eta", 1, -d.W0, d.W0, cost=d.lam)
    leaves = np.flatnonzero(leaf)
    z = lp.add_vars("z", len(leaves), 0.0, cost=d.lam * p[leaves] / (1 - d.beta))
    lp.offset = d.W0 * float(p[leaves].sum())

    root = np.array([0])
    _node_rows(lp, d, w[root], yp[root], ym[root], None, np.ones((1, K + 1)), (d.W0 * d.w_prev)[None, :])
    rest = np.arange(1, L)
    _node_rows(
        lp,
        d,
        w[rest],
        yp[rest],
        ym[rest],
        w[tree.parent[rest]],
        _growth(tree, rest),
        np.zeros((len(rest), K + 1)),
    )
    r20 = lp.add_rows("(20) CVaR", len(leaves), lo=d.W0)
    lp.add_entries(r20, z, np.ones(len(leaves)))
    lp.add_entries(r20, np.repeat(eta, len(leaves)), np.ones(len(leaves)))
    for k in range(K + 1):
        lp.add_entries(r20, w[leaves, k], np.ones(len(leaves)))
    return lp.build(), {"w": w, "yp": yp, "ym": ym, "eta": eta, "z": z}


def solve_extensive(tree: ScenarioTree, d: SleeveData) -> MultistageSolution:
    model, b = extensive_form(tree, d)
    res = solve_lp(model)
    W = res.x[b["w"][0]]
    return MultistageSolution(
        obj=res.obj, w_root=W / d.W0, time=res.time, size=model.shape, eta=float(res.x[b["eta"]][0])
    )


# ----------------------------------------------------------------------------- scenario form (PH)
def path_problems(tree: ScenarioTree, d: SleeveData) -> list[ScenarioLP]:
    """One LP per root-to-leaf path with the costs f_s of spec 13 §5.

    Non-anticipative entries: eta (key 0) and the 3K+1 variables of every node of
    stage h < H (key 1 + node * nv + v).
    """
    K, H, nv = tree.K, tree.H, d.nv
    out = []
    for path in tree.paths():
        lp = ModelBuilder()
        eta = lp.add_vars("eta", 1, -d.W0, d.W0, cost=d.lam)
        w = np.zeros((H + 1, K + 1), int)
        yp = np.zeros((H + 1, K), int)
        ym = np.zeros((H + 1, K), int)
        for h in range(H + 1):
            cost = -1.0 if h == H else 0.0
            w[h] = lp.add_vars(f"w{h}", K + 1, np.r_[-np.inf, np.zeros(K)], cost=cost)
            yp[h] = lp.add_vars(f"yp{h}", K, 0.0)
            ym[h] = lp.add_vars(f"ym{h}", K, 0.0)
        z = lp.add_vars("z", 1, 0.0, cost=d.lam / (1 - d.beta))
        lp.offset = d.W0
        _node_rows(lp, d, w[[0]], yp[[0]], ym[[0]], None, np.ones((1, K + 1)), (d.W0 * d.w_prev)[None, :])
        for h in range(1, H + 1):
            _node_rows(
                lp, d, w[[h]], yp[[h]], ym[[h]], w[[h - 1]], _growth(tree, path[[h]]), np.zeros((1, K + 1))
            )
        r20 = lp.add_rows("(20) CVaR", 1, lo=d.W0)
        lp.add_entries(np.repeat(r20, K + 3), np.r_[z, eta, w[H]], np.ones(K + 3))
        model = lp.build()
        na_cols = [eta]
        na_keys = [np.array([0])]
        for h in range(H):
            cols = np.r_[w[h], yp[h], ym[h]]
            na_cols.append(cols)
            na_keys.append(1 + path[h] * nv + np.arange(nv))
        out.append(
            ScenarioLP(
                model=model,
                prob=float(tree.p[path[-1]]),
                na_cols=np.concatenate(na_cols),
                na_keys=np.concatenate(na_keys),
            )
        )
    return out


def root_from_keys(xhat: dict[int, float] | np.ndarray, d: SleeveData) -> np.ndarray:
    """Root allocation (K + 1,) from the PH averages (keys 1..K+1 are w at node 0)."""
    return np.array([xhat[1 + v] for v in range(d.K + 1)]) / d.W0


# ----------------------------------------------------------------------------- stage form (SDDP)
class SleeveMarkov:
    """Stage problems of spec 13 §6. State after stage h: (w_0..w_K, eta), K + 2 numbers."""

    def __init__(self, tree: ScenarioTree, d: SleeveData) -> None:
        self.tree, self.d = tree, d
        self.H = tree.H
        self.root_regime = tree.root_regime
        self.n_state = d.K + 2

    def outcomes(self, h: int, g: int) -> list[tuple[tuple[int, int, int], float, int]]:
        s = self.tree.sets[(h, g)]
        return [((h, g, o), float(s.p[o]), int(s.next_regime[o])) for o in range(len(s))]

    def stage(self, h: int, key) -> StageLP:
        d, K = self.d, self.d.K
        lp = ModelBuilder()
        last = h == self.H
        w = lp.add_vars("w", K + 1, np.r_[-np.inf, np.zeros(K)], cost=-1.0 if last else 0.0)
        yp = lp.add_vars("y_plus", K, 0.0)
        ym = lp.add_vars("y_minus", K, 0.0)
        eta = lp.add_vars("eta", 1, -d.W0, d.W0, cost=d.lam if h == 0 else 0.0)
        theta = None if last else lp.add_vars("theta", 1, -2 * d.W0, np.inf, cost=1.0)
        z = lp.add_vars("z", 1, 0.0, cost=d.lam / (1 - d.beta)) if last else None
        if h == 0:
            growth = np.ones(K + 1)
            _node_rows(lp, d, w[None], yp[None], ym[None], None, growth[None], (d.W0 * d.w_prev)[None])
            state_rows = np.zeros(0, int)
            T = np.zeros((0, 0))
        else:
            _, g, o = key
            s = self.tree.sets[(h, g)]
            growth = np.r_[1 + self.tree.R0, 1 + s.Rex[o] + self.tree.R0]
            first = lp.n_rows
            _node_rows(lp, d, w[None], yp[None], ym[None], None, growth[None], np.zeros((1, K + 1)))
            # rows (17) k = 1..K then (18) cash; their right-hand sides are (1 + R) times the state
            bal = first + np.arange(K + 1)
            re = lp.add_rows("eta carried", 1, lo=0.0, hi=0.0)
            lp.add_entries(re, eta, [1.0])
            state_rows = np.r_[bal, re]
            T = np.zeros((K + 2, K + 2))
            for k in range(1, K + 1):
                T[k - 1, k] = growth[k]  # row of sleeve k <- state entry w_k
            T[K, 0] = growth[0]  # cash row <- state entry w_0
            T[K + 1, K + 1] = 1.0  # eta row <- state eta
        if last:
            r20 = lp.add_rows("(20) CVaR", 1, lo=d.W0)
            lp.add_entries(np.repeat(r20, K + 3), np.r_[z, eta, w], np.ones(K + 3))
            lp.offset = d.W0
        model = lp.build()
        state_cols = np.zeros(0, int) if last else np.r_[w, eta]
        return StageLP(
            model=model,
            state_rows=state_rows,
            T=T,
            state_cols=state_cols,
            theta=None if theta is None else int(theta[0]),
        )


# ----------------------------------------------------------------------------- inputs and mapping
def history_for(signals, regimes: np.ndarray, j: int, j0: int) -> TreeHistory:
    """Past weeks j0 <= i <= j - 2 with their regime pairs (g_i, g_{i+1})."""
    weeks = np.arange(j0, j - 1)
    Rex = np.nan_to_num(signals.Rex[weeks])
    return TreeHistory(Rex=Rex, g_now=regimes[weeks], g_next=regimes[weeks + 1])


def root_mapping(a: np.ndarray, gamma: np.ndarray, cap: float, min_cap: float) -> tuple[np.ndarray, float]:
    """D15: sleeve weights w_k = a_k / mean(a) and leverage cap min{cap, max(gamma'a, min_cap)}."""
    abar = float(np.mean(a))
    w = a / abar if abar > 1e-12 else np.zeros_like(a)
    Lt = min(cap, max(float(gamma @ a), min_cap))
    return w, Lt


def drift(w_root: np.ndarray, sleeve_ret: np.ndarray, cash_ret: float) -> np.ndarray:
    """Allocation after one week: w_k (1 + R_k) / total, with R_k = R^ex_k + R0 for sleeves."""
    g = np.r_[1 + cash_ret, 1 + sleeve_ret + cash_ret]
    new = w_root * g
    total = new.sum()
    if total <= 0:
        raise ValueError("wealth is not positive after the week")
    return new / total
