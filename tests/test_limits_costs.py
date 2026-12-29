"""Spec 10: limit rows, caps and costs."""

from __future__ import annotations

import numpy as np
import pytest

from spmm.config import default_config
from spmm.costs import optimization_costs, trade_cost
from spmm.limits import N_ROWS, Limits, build_limits, caps, limit_matrices
from spmm.universe import IX, N


def _golden_matrices():
    cfg = default_config().limits
    omega = np.zeros(N)
    m = np.zeros(N)
    for t, sig, margin in (("ES=F", 0.15, 0.06), ("XLK", 0.20, 1.0), ("ZN=F", 0.06, 0.02)):
        omega[IX[t]] = sig / float(cfg.sigma_ref)
        m[IX[t]] = margin
    Bp, Bm = limit_matrices(
        omega, m, m, float(cfg.leverage), 1 - float(cfg.c_min), float(cfg.class_cap), float(cfg.currency_cap)
    )
    x = np.zeros(N)
    x[IX["ES=F"]], x[IX["XLK"]], x[IX["ZN=F"]] = 0.5, 0.3, -1.0
    return Limits(Bp, Bm, np.ones(N), np.ones(N), omega, float(cfg.leverage)), x, omega


def test_usage_golden():
    lim, x, omega = _golden_matrices()
    assert omega[[IX["ES=F"], IX["XLK"], IX["ZN=F"]]] == pytest.approx([1.0, 1.3333333, 0.4])
    u = lim.usage(x)
    assert u[0] == pytest.approx(0.3250)
    assert u[1] == pytest.approx(0.35 / 0.9)
    assert u[2] == pytest.approx(0.6) and u[13] == pytest.approx(-0.6)
    assert u[14] == pytest.approx(0.4 / 1.5) and u[3] == pytest.approx(-0.4 / 1.5)
    others = np.setdiff1d(np.arange(N_ROWS), [0, 1, 2, 3, 13, 14])
    assert np.allclose(u[others], 0.0)


def test_usage_properties():
    lim, _, _ = _golden_matrices()
    x = np.random.default_rng(8).standard_normal(N)
    u = lim.usage(x)
    assert np.allclose(u[2:13], -u[13:24])
    assert np.allclose(lim.usage(2.5 * x), 2.5 * u)
    assert (lim.Bp[:2] >= 0).all() and (lim.Bm[:2] >= 0).all()


def test_caps_golden():
    omega = np.array([0.375 / 0.15])
    vbar, xbar = caps(np.array([50e6]), 100e6, omega, 0.10, 5.0, 0.5)
    assert vbar[0] == pytest.approx(0.05) and omega[0] == pytest.approx(2.5)
    assert xbar[0] == pytest.approx(0.20)
    lim = Limits(np.zeros((N_ROWS, 1)), np.zeros((N_ROWS, 1)), vbar, xbar, omega, 4.0)
    assert lim.xbar_eff(np.array([0.30]))[0] == pytest.approx(0.25)
    assert caps(np.array([50e6]), 100e6, np.array([0.0]), 0.10, 5.0, 0.5) == (0.0, 0.0)


def test_cost_goldens():
    assert max(0.5e-4, 0.005 / 25) * 1e4 == pytest.approx(2.0)
    assert 0.7 * 0.01 * np.sqrt(min(0.01 * 1.0, 0.10)) * 1e4 == pytest.approx(7.0)
    assert 0.7 * 0.01 * np.sqrt(min(0.01 / 0.05 * 1.0, 0.10)) * 1e4 == pytest.approx(22.136, abs=1e-3)
    c = trade_cost(np.array([10.0]), np.array([2e-4]), 0.7, np.array([0.01]), np.array([1000.0]))
    assert c[0] == pytest.approx(0.0090)
    assert trade_cost(np.array([10.0]), np.array([2e-4]), 0.7, np.array([0.01]), np.array([0.0]))[
        0
    ] == pytest.approx(0.002)


@pytest.mark.data
def test_real_limits_and_costs(market):
    t = int(market.cal.dec_pos[market.cal.index_of("2016-06-29")])
    lim = build_limits(market, t, 1e8)
    assert lim.Bp.shape == (N_ROWS, N)
    assert (lim.vbar >= 0).all() and (lim.xbar >= 0).all()
    assert np.all(
        lim.xbar <= float(market.cfg.liquidity.risk_cap) / np.where(lim.omega > 0, lim.omega, np.inf) + 1e-12
    )
    c, f = optimization_costs(market, t, 1e8)
    assert (c > 0).all() and (f >= 0).all()
    big, _ = optimization_costs(market, t, 1e10)
    assert (big >= c - 1e-15).all()  # a larger fund never trades cheaper
    doubled = market.cfg.override(costs={"cost_multiplier": 2.0})
    from spmm.market import Market

    c2, _ = optimization_costs(Market.from_panel(market.panel, doubled), t, 1e8)
    assert np.allclose(c2, 2 * c)
