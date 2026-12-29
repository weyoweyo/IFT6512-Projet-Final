"""Spec 16 item 3: solver wrappers."""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp

from spmm.models.build import ModelBuilder
from spmm.models.solve import QPForm, solve_lp, solve_model_qp


def _lp(integer: bool = False):
    lp = ModelBuilder()
    x = lp.add_vars("x", 1, 0.0, cost=-1.0, integer=integer)
    y = lp.add_vars("y", 1, 0.0, cost=-1.0)
    r = lp.add_rows("x + y <= 1", 1, hi=1.0)
    lp.add_block(r, np.r_[x, y], np.array([[1.0, 1.0]]))
    return lp.build()


@pytest.mark.parametrize("ipm", [False, True])
def test_lp_value_and_dual(ipm):
    res = solve_lp(_lp(), ipm=ipm)
    assert res.obj == pytest.approx(-1.0)
    assert res.row_dual[0] == pytest.approx(-1.0)


def test_mip_value():
    assert solve_lp(_lp(integer=True)).obj == pytest.approx(-1.0)


def test_qp():
    lp = ModelBuilder()
    lp.add_vars("x", 1, -10.0, 10.0, cost=-1.0)
    model = lp.build()
    res = solve_model_qp(model, sp.csc_matrix(np.array([[1.0]])))
    assert res.x[0] == pytest.approx(1.0, abs=1e-7)
    assert res.obj == pytest.approx(-0.5, abs=1e-7)


def test_qp_resolve_matches_new_solve():
    lp = ModelBuilder()
    x = lp.add_vars("x", 2, 0.0, 5.0, cost=0.0)
    r = lp.add_rows("sum", 1, hi=3.0)
    lp.add_block(r, x, np.ones((1, 2)))
    model = lp.build()
    form = QPForm(model)
    P = sp.csc_matrix(np.diag([1.0, 2.0]))
    form.solve(P, np.array([-1.0, -1.0]))
    again = form.resolve(np.array([3.0, 4.0]), np.array([-2.0, -1.0]))
    fresh = QPForm(model).solve(sp.csc_matrix(np.diag([3.0, 4.0])), np.array([-2.0, -1.0]))
    assert np.allclose(again.x, fresh.x, atol=1e-7)
    assert again.x == pytest.approx([2 / 3, 1 / 4], abs=1e-7)
