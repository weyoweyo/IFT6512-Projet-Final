"""Scenario tree of the multistage sleeve model (spec 13 §3, D14).

For each stage h = 1..H and parent regime g there is one outcome set O(h, g), shared
by every node of stage h-1 in regime g. For each next regime g' it holds n(h, g')
past weeks drawn from {j : g_j = g, g_{j+1} = g'}, each with probability
P(g, g') / n(h, g'). The sleeve returns of a set are re-centred on the model mean
mu, and a set that admits an arbitrage (a sleeve mix that never loses) is redrawn.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np

from spmm.models.build import ModelBuilder
from spmm.models.solve import solve_lp
from spmm.seeds import rng as seeded_rng

log = logging.getLogger(__name__)

CALM, STRESS = 0, 1

# outcomes per stage as (to calm, to stress); about 500 paths each (spec 13 §3, IR Table 5)
SHAPES: dict[int, list[tuple[int, int]]] = {
    1: [(256, 256)],
    2: [(11, 11), (12, 11)],
    3: [(4, 4)] * 3,
    4: [(3, 2)] * 3 + [(2, 2)],
}


def shape(H: int, per_regime: int | None = None) -> list[tuple[int, int]]:
    """Outcome counts per stage; ``per_regime`` overrides with (n, n) at every stage (E3a large trees)."""
    if per_regime is not None:
        return [(per_regime, per_regime)] * H
    return SHAPES[H]


def transition_matrix(g_now: np.ndarray, g_next: np.ndarray) -> np.ndarray:
    """Counts of (g_j, g_{j+1}) plus one in every cell, rows normalized (add-one smoothing)."""
    P = np.ones((2, 2))
    np.add.at(P, (g_now.astype(int), g_next.astype(int)), 1.0)
    return P / P.sum(axis=1, keepdims=True)


@dataclass
class OutcomeSet:
    Rex: np.ndarray  # (n_o, K) re-centred sleeve excess returns
    next_regime: np.ndarray  # (n_o,)
    p: np.ndarray  # (n_o,) conditional probabilities, sum 1
    weeks: np.ndarray  # (n_o,) index of the past week used (-1 if given by hand)
    redraws: int = 0
    fallback: bool = False  # a pool was empty and a wider pool was used

    def __len__(self) -> int:
        return len(self.p)


def has_arbitrage(Rex: np.ndarray, tol: float = 1e-12) -> bool:
    """True if some a >= 0, 1'a = 1 has sum_k a_k Rex[o, k] >= 0 for every outcome o.

    Solved as max t s.t. Rex a >= t, a in the simplex (always feasible).
    """
    n, K = Rex.shape
    lp = ModelBuilder()
    a = lp.add_vars("a", K, 0.0, 1.0)
    t = lp.add_vars("t", 1, -np.inf, np.inf, cost=-1.0)
    r = lp.add_rows("worst outcome", n, lo=0.0)
    lp.add_block(r, a, Rex)
    lp.add_entries(r, np.repeat(t, n), -np.ones(n))
    s = lp.add_rows("simplex", 1, lo=1.0, hi=1.0)
    lp.add_block(s, a, np.ones((1, K)))
    res = solve_lp(lp.build())
    return -res.obj >= -tol


@dataclass
class TreeHistory:
    """Past weeks with a known outcome (j0 <= j <= J - 2)."""

    Rex: np.ndarray  # (n, K) net sleeve excess returns at 10% volatility
    g_now: np.ndarray  # (n,) regime at t_j
    g_next: np.ndarray  # (n,) regime at t_{j+1}

    @property
    def P(self) -> np.ndarray:
        return transition_matrix(self.g_now, self.g_next)


def draw_set(
    hist: TreeHistory,
    g: int,
    counts: tuple[int, int],
    mu: np.ndarray,
    P: np.ndarray,
    rng_for,
    max_redraws: int = 50,
) -> OutcomeSet:
    """One outcome set O(h, g); ``rng_for(redraw)`` gives the generator of each attempt."""
    for redraw in range(max_redraws + 1):
        rng = rng_for(redraw)
        weeks, nxt, prob, fb = [], [], [], False
        for g2 in (CALM, STRESS):
            n = counts[g2]
            pool = np.flatnonzero((hist.g_now == g) & (hist.g_next == g2))
            if len(pool) == 0:
                fb = True
                pool = np.flatnonzero(hist.g_next == g2)
                if len(pool) == 0:
                    pool = np.arange(len(hist.g_now))
            pick = rng.choice(pool, size=n, replace=len(pool) < n)
            weeks.append(pick)
            nxt.append(np.full(n, g2))
            prob.append(np.full(n, P[g, g2] / n))
        weeks = np.concatenate(weeks)
        p = np.concatenate(prob)
        R = hist.Rex[weeks]
        R = R - p @ R + mu
        if not has_arbitrage(R):
            return OutcomeSet(R, np.concatenate(nxt), p, weeks, redraw, fb)
    log.warning("outcome set (g=%d) still admits arbitrage after %d redraws", g, max_redraws)
    return OutcomeSet(R, np.concatenate(nxt), p, weeks, max_redraws, fb)


@dataclass
class ScenarioTree:
    """The unfolded tree. Node 0 is the root; nodes are stored stage by stage."""

    H: int
    R0: float
    root_regime: int
    sets: dict[tuple[int, int], OutcomeSet]
    parent: np.ndarray
    stage: np.ndarray
    regime: np.ndarray  # regime after the week that leads to the node
    outcome: np.ndarray  # index in the outcome set (-1 at the root)
    Rex: np.ndarray  # (L, K) sleeve excess return of the week that leads to the node
    p: np.ndarray  # (L,) unconditional probability
    meta: dict = field(default_factory=dict)

    @property
    def n_nodes(self) -> int:
        return len(self.parent)

    @property
    def K(self) -> int:
        return self.Rex.shape[1]

    @property
    def leaves(self) -> np.ndarray:
        return np.flatnonzero(self.stage == self.H)

    @property
    def n_paths(self) -> int:
        return len(self.leaves)

    def paths(self) -> np.ndarray:
        """(P, H + 1) node ids from the root to each leaf."""
        leaves = self.leaves
        out = np.zeros((len(leaves), self.H + 1), int)
        cur = leaves.copy()
        for h in range(self.H, -1, -1):
            out[:, h] = cur
            cur = self.parent[cur]
        return out

    def children(self) -> list[np.ndarray]:
        kids: list[list[int]] = [[] for _ in range(self.n_nodes)]
        for l in range(1, self.n_nodes):
            kids[self.parent[l]].append(l)
        return [np.array(k, int) for k in kids]

    @classmethod
    def from_sets(
        cls,
        sets: dict[tuple[int, int], OutcomeSet],
        root_regime: int,
        H: int,
        R0: float,
        meta: dict | None = None,
    ) -> ScenarioTree:
        K = next(iter(sets.values())).Rex.shape[1]
        parent, stage, regime, outcome, Rex, p = [-1], [0], [root_regime], [-1], [np.zeros(K)], [1.0]
        frontier = [0]
        for h in range(1, H + 1):
            nxt = []
            for l in frontier:
                s = sets[(h, regime[l])]
                for o in range(len(s)):
                    parent.append(l)
                    stage.append(h)
                    regime.append(int(s.next_regime[o]))
                    outcome.append(o)
                    Rex.append(s.Rex[o])
                    p.append(p[l] * s.p[o])
                    nxt.append(len(parent) - 1)
            frontier = nxt
        return cls(
            H,
            float(R0),
            int(root_regime),
            sets,
            np.array(parent),
            np.array(stage),
            np.array(regime),
            np.array(outcome),
            np.array(Rex),
            np.array(p),
            meta or {},
        )


def build_tree(
    hist: TreeHistory,
    root_regime: int,
    mu: np.ndarray,
    R0: float,
    H: int,
    date,
    tree_no: int = 1,
    per_regime: int | None = None,
    max_redraws: int = 50,
    base_seed: int | None = None,
) -> ScenarioTree:
    """Draw the outcome sets of every (stage, regime) and unfold the tree (spec 13 §3).

    Seeds: hash of (base, date, "tree", tree number, stage, regime, redraw).
    """
    P = hist.P
    counts = shape(H, per_regime)
    sets = {}
    for h in range(1, H + 1):
        for g in (CALM, STRESS):
            sets[(h, g)] = draw_set(
                hist,
                g,
                counts[h - 1],
                mu,
                P,
                lambda redraw, h=h, g=g: seeded_rng(str(date), "tree", tree_no, h, g, redraw, base=base_seed),
                max_redraws,
            )
    # only the sets reachable from the root are unfolded; the others are kept for SDDP
    tree = ScenarioTree.from_sets(
        sets,
        root_regime,
        H,
        R0,
        meta={
            "P": P,
            "redraws": sum(s.redraws for s in sets.values()),
            "fallback": any(s.fallback for s in sets.values()),
        },
    )
    return tree
