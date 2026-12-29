"""Specs 11, 12, 14: chance constraint, two-stage model, value of information, baselines."""

from __future__ import annotations

import numpy as np
import pytest

from conftest import one_instrument, scenarios
from spmm.baselines import b1
from spmm.models import chance as cc
from spmm.models import meanvar
from spmm.models import twostage as ts


# ----------------------------------------------------------------------------- spec 11
@pytest.fixture
def cc_toy():
    return one_instrument(x_cap=10.0, v_cap=10.0), scenarios([0.03, 0.01, -0.01, -0.02], [1, 1, 1.25, 2.0])


@pytest.mark.parametrize("eps, x", [(0.0, 1.9608), (0.25, 3.1311), (0.5, 4.0)])
def test_form_a_golden(cc_toy, eps, x):
    inp, sc = cc_toy
    sol = cc.solve_form_a(inp, sc, eps, time_limit=30)
    assert sol.x[0] == pytest.approx(x, abs=5e-5)
    assert sol.in_sample_breach <= eps + 1e-12


@pytest.mark.parametrize("eps, x", [(0.25, 1.9608), (0.5, 2.5465)])
def test_form_b_golden(cc_toy, eps, x):
    inp, sc = cc_toy
    assert cc.solve_form_b(inp, sc, eps).x[0] == pytest.approx(x, abs=5e-5)


def test_plain_lp_uses_full_leverage(cc_toy):
    inp, sc = cc_toy
    assert cc.solve_plain(inp, sc).x[0] == pytest.approx(4.0)


# ----------------------------------------------------------------------------- spec 12
@pytest.fixture
def ts_toy():
    inp = one_instrument(x_cap=1e6, v_cap=0.5, cost=0.001, vbar_today=1e6)
    return inp, scenarios([0.03, -0.02], [1.0, 2.0])


def test_two_stage_goldens(ts_toy):
    inp, sc = ts_toy
    rp = ts.solve(inp, sc, lam=0.0)
    assert rp.obj == pytest.approx(-0.0092847, abs=5e-8)
    assert rp.x[0] == pytest.approx(2.5 / 1.022, abs=5e-5)
    mv = ts.mean_value(inp, sc)
    assert mv.obj == pytest.approx(-0.0119889, abs=5e-8) and mv.x[0] == pytest.approx(3.1847, abs=5e-5)
    assert ts.evaluate(inp, sc, mv.x, 0.0) == pytest.approx(-0.0075215, abs=5e-8)
    assert ts.evaluate(inp, sc, mv.x, 0.0, exact=True) == pytest.approx(-0.0075215, abs=5e-8)
    voi = ts.value_of_information(inp, sc)
    assert voi.WS == pytest.approx(-0.0875750, abs=5e-8)
    assert voi.VSS == pytest.approx(0.0017632, abs=5e-8)
    assert voi.EVPI == pytest.approx(0.0782903, abs=5e-8)
    assert voi.WS <= voi.RP <= voi.EEV


@pytest.mark.parametrize(
    "lam, obj, x", [(0.0, -0.0092847, 2.4462), (0.1, -0.0040477, 2.4462), (0.2, 0.0, 0.0)]
)
def test_cvar_goldens(ts_toy, lam, obj, x):
    inp, sc = ts_toy
    sol = ts.solve(inp, sc, lam=lam, beta=0.5)
    assert sol.obj == pytest.approx(obj, abs=5e-8)
    assert sol.x[0] == pytest.approx(x, abs=5e-5)


def test_cvar_fast_evaluation_bounds_exact(ts_toy):
    inp, sc = ts_toy
    x = ts.solve(inp, sc, lam=0.0).x
    assert ts.evaluate(inp, sc, x, 0.1, 0.5) >= ts.evaluate(inp, sc, x, 0.1, 0.5, exact=True) - 1e-12


def test_static_variant(ts_toy):
    inp, sc = ts_toy
    st = ts.solve(inp, sc, lam=0.0, recourse=False)
    assert st.obj == pytest.approx(-0.0078278, abs=5e-8)
    assert st.x[0] == pytest.approx(1.9569, abs=5e-5)
    assert st.obj - ts.solve(inp, sc, lam=0.0).obj == pytest.approx(0.0014569, abs=5e-8)


# ----------------------------------------------------------------------------- spec 14
def test_b1_scaling_golden():
    inp = one_instrument(x_cap=1e6, v_cap=1e6)
    inp.Sigma = np.zeros((30, 30))
    inp.Sigma[0, 0] = 0.26**2 / 52
    inp.holdings = np.zeros((5, 30))
    inp.holdings[:, 0] = 0.2
    lev = 2.5 / (0.10 / 0.26)
    inp.limits.Bp[0, 0] = inp.limits.Bm[0, 0] = lev
    steps = b1(inp, 0.10)
    assert steps.vol_scale == pytest.approx(0.3846, abs=5e-5)
    assert steps.cut == pytest.approx(2.5)
    assert steps.x[0] == pytest.approx(0.4 * steps.x1[0])


def test_b3_unconstrained_book():
    inp = one_instrument(x_cap=1e6, v_cap=1e6)
    inp.Sigma = np.zeros((30, 30))
    inp.Sigma[0, 0] = 0.02**2
    inp.alpha[0] = 0.001
    sol = meanvar.solve(inp, 10.0)
    assert sol.x[0] == pytest.approx(0.001 / (10 * 0.02**2), abs=1e-6)
