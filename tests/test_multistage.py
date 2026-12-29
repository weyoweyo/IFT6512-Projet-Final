"""Spec 13: multistage toy, farmer problem, scenario tree, progressive hedging, SDDP."""

from __future__ import annotations

import numpy as np
import pytest

from spmm.models import farmer
from spmm.models import multistage as ms
from spmm.models.ph import ProgressiveHedging, extensive_with_na
from spmm.models.sddp import SDDP
from spmm.models.solve import solve_lp
from spmm.models.tree import OutcomeSet, ScenarioTree, has_arbitrage, shape
from spmm.seeds import rng


def _toy(lam):
    s = OutcomeSet(
        Rex=np.array([[0.10], [-0.05]]),
        next_regime=np.array([0, 0]),
        p=np.array([0.5, 0.5]),
        weeks=np.array([-1, -1]),
    )
    tree = ScenarioTree.from_sets({(1, 0): s, (1, 1): s}, 0, 1, 0.0)
    d = ms.SleeveData(
        gamma=np.array([2.0]),
        kappa=np.zeros(1),
        w_prev=np.array([1.0, 0.0]),
        lam=lam,
        beta=0.5,
        L=4.0,
        W0=1.0,
    )
    return tree, d


@pytest.mark.parametrize("lam, w, obj", [(0.0, 2.0, -0.05), (0.2, 2.0, -0.03), (0.6, 0.0, 0.0)])
def test_toy_tree(lam, w, obj):
    tree, d = _toy(lam)
    sol = ms.solve_extensive(tree, d)
    assert sol.w_root[1] == pytest.approx(w, abs=1e-7)
    assert sol.obj == pytest.approx(obj, abs=1e-9)
    if w:
        assert sol.w_root[0] == pytest.approx(1 - w, abs=1e-7)
    # node form and scenario form with explicit non-anticipativity rows agree
    assert solve_lp(extensive_with_na(ms.path_problems(tree, d))).obj == pytest.approx(sol.obj, abs=1e-7)
    # SDDP closes the gap
    r = SDDP(ms.SleeveMarkov(tree, d), paths_per_iter=2, rng=rng("toy", lam)).run(max_iter=20, stop_gap=1e-9)
    assert r.lower == pytest.approx(sol.obj, abs=1e-7) and r.upper == pytest.approx(sol.obj, abs=1e-7)


def test_farmer_extensive_form():
    obj, x = farmer.solve_extensive()
    assert obj == pytest.approx(farmer.RP, abs=0.5)
    assert x == pytest.approx([170, 80, 250], abs=1e-6)
    assert farmer.wait_and_see() == pytest.approx(farmer.WS, abs=0.5)
    assert farmer.expected_value_solution() == pytest.approx(farmer.EEV, abs=0.5)


@pytest.mark.parametrize("mult, adaptive", [(1.0, False), (0.1, False), (1.0, True)])
def test_farmer_progressive_hedging(mult, adaptive):
    ph = ProgressiveHedging(farmer.scenario_problems(), wrong_floor=1.0)
    r = ph.run(mult * ph.reference_penalty(0.10), adaptive, v_star=farmer.RP)
    assert r.status == "Converged"
    assert abs(r.objective - farmer.RP) <= 1e-3 * abs(farmer.RP)
    assert [r.xhat[k] for k in range(3)] == pytest.approx([170, 80, 250], rel=1e-3)


def test_farmer_sddp():
    r = SDDP(farmer.FarmerMarkov(), paths_per_iter=3, rng=rng("farmer")).run(max_iter=50, stop_gap=1e-6)
    assert r.lower == pytest.approx(farmer.RP, abs=0.5) and r.upper == pytest.approx(farmer.RP, abs=0.5)
    assert r.root_x[:3] == pytest.approx([170, 80, 250], abs=1e-4)


def test_arbitrage_flag():
    R = np.array([[0.01, -0.02], [0.0, 0.03], [0.02, -0.01]])
    assert has_arbitrage(R)  # the first sleeve never loses
    assert not has_arbitrage(np.array([[0.01, -0.02], [-0.02, 0.01]]))  # a1 > 2 a2 and a2 > 2 a1


@pytest.mark.parametrize("H, leaves", [(1, 512), (2, 506), (3, 512), (4, 500)])
def test_shapes(H, leaves):
    assert np.prod([sum(s) for s in shape(H)]) == leaves  # about 500 paths at every horizon


# ----------------------------------------------------------------------------- real trees
@pytest.fixture(scope="module")
def ctx():
    from spmm.experiments.common import load_context

    return load_context()


@pytest.mark.data
def test_real_tree_shape_and_moments(ctx):
    from spmm.experiments.e3 import tree_at

    j = ctx.j_of("2015-08-26")
    T, d = tree_at(ctx, j, 3)
    assert T.n_nodes == 585 and T.n_paths == 512
    assert T.p[T.leaves].sum() == pytest.approx(1.0, abs=1e-12)
    mu = ctx.signals.mu(j, ctx.settings.theta)
    for s in T.sets.values():
        assert np.allclose(s.p @ s.Rex, mu, atol=1e-12)
        assert s.weeks.max() <= j - 2  # no outcome after week j - 2
    T2, _ = tree_at(ctx, j, 3)
    assert np.array_equal(T.Rex, T2.Rex)


@pytest.mark.data
@pytest.mark.slow
def test_real_tree_sddp_bounds(ctx):
    from spmm.experiments.e3 import tree_at

    j = ctx.j_of("2013-01-02")
    T, d = tree_at(ctx, j, 3, lam_ms=0.0)
    v = ms.solve_extensive(T, d).obj
    r = SDDP(ms.SleeveMarkov(T, d), 8, rng("2013-01-02", "sddp-test")).run(max_iter=100, stop_gap=0.01)
    h = r.history
    assert h.lower.is_monotonic_increasing
    assert (h.lower <= v + 1e-6).all()
    assert (h.upper.dropna() >= v - 1e-6).all()
    assert r.upper - r.lower <= 0.011


@pytest.mark.data
def test_identity_full_leverage(ctx):
    """One sleeve with a positive mean, lambda_ms = 0, kappa = 0: full leverage at every node."""
    s = OutcomeSet(
        Rex=np.array([[0.02], [-0.01]]),
        next_regime=np.array([0, 0]),
        p=np.array([0.5, 0.5]),
        weeks=np.array([-1, -1]),
    )
    tree = ScenarioTree.from_sets({(h, g): s for h in (1, 2) for g in (0, 1)}, 0, 2, 0.0)
    d = ms.SleeveData(
        gamma=np.array([1.0]),
        kappa=np.zeros(1),
        w_prev=np.array([1.0, 0.0]),
        lam=0.0,
        beta=0.95,
        L=4.0,
        W0=1.0,
    )
    sol = ms.solve_extensive(tree, d)
    assert sol.w_root[1] == pytest.approx(4.0, abs=1e-7)
