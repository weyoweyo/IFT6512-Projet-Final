"""Spec 09: filtered historical simulation, kernel weights, re-centring, sampling, CVaR."""

from __future__ import annotations

import numpy as np
import pytest

from spmm.market import Market
from spmm.scenarios import (
    ScenarioSet,
    fhs_paths,
    kernel_weights,
    multiplier,
    raw_pool,
    sample,
    weighted_cvar,
    with_mean,
)
from spmm.seeds import rng


def test_recursion_golden():
    E = np.array([1, -1, 2, 0, 0.5, -0.5], float).reshape(1, 6, 1)
    week, sig7 = fhs_paths(np.array([0.01]), E, 0.94)
    assert week[0, 0] == pytest.approx(0.009894, abs=5e-7)
    assert sig7[0, 0] == pytest.approx(0.0100579, abs=5e-8)
    assert multiplier(sig7, np.array([0.01]), 3.0)[0] == pytest.approx(1.005792, abs=5e-7)
    assert multiplier(100 * sig7, np.array([0.01]), 3.0)[0] == 3.0


def test_kernel_golden():
    w = kernel_weights(np.log([20.0, 30.0]), np.log(20.0), np.array([262.0, 10.0]), 0.3, 252.0)
    assert w == pytest.approx([0.5548, 0.4452], abs=5e-5)
    assert 1 / np.sum(w**2) == pytest.approx(1.976, abs=5e-4)
    flat = kernel_weights(np.log([20.0, 30.0, 12.0]), np.log(20.0), np.array([1.0, 2.0, 3.0]), np.inf, np.inf)
    assert np.allclose(flat, 1 / 3)


def test_recentring_golden():
    w = kernel_weights(np.log([20.0, 30.0]), np.log(20.0), np.array([262.0, 10.0]), 0.3, 252.0)
    s = ScenarioSet(R=np.array([[0.02], [-0.01]]), sigma=np.ones(2), p=w, days=np.arange(2))
    r = with_mean(s, np.array([0.001]))
    assert r.R[:, 0] == pytest.approx([0.014356, -0.015644], abs=5e-6)
    assert w @ r.R[:, 0] == pytest.approx(0.001, abs=1e-15)


def test_cvar_golden():
    loss = np.array([1, 2, 3, 4, 10.0])
    p = np.full(5, 0.2)
    assert weighted_cvar(loss, p, 0.8) == pytest.approx(10.0)
    assert weighted_cvar(loss, p, 0.6) == pytest.approx(7.0)


def test_sampling_seed_and_mean_match():
    R = np.random.default_rng(7).standard_normal((200, 30)) * 0.01
    pool = ScenarioSet(R=R, sigma=np.ones(200), p=np.full(200, 1 / 200), days=np.arange(200))
    alpha = np.full(30, 0.001)
    a = sample(pool, 50, rng("d", "weekly-sample", 0, 50), alpha)
    b = sample(pool, 50, rng("d", "weekly-sample", 0, 50), alpha)
    c = sample(pool, 50, rng("d", "weekly-sample", 1, 50), alpha)
    assert np.array_equal(a.R, b.R)
    assert not np.array_equal(a.R, c.R)
    assert np.allclose(a.p @ a.R, alpha, atol=1e-12)


@pytest.mark.data
def test_pool_on_real_data(market, signals):
    j = market.cal.index_of("2015-08-26")
    t = int(signals.pos[j])
    alpha = signals.alpha(j, 0.5)
    raw = raw_pool(market, t)
    pool = raw.pool(alpha, 0.3, 252.0)
    assert pool.p.sum() == pytest.approx(1.0, abs=1e-12)
    assert np.allclose(pool.p @ pool.R, alpha, atol=1e-12)
    assert np.all((pool.sigma > 0) & (pool.sigma <= float(market.cfg.scenarios.multiplier_cap)))
    assert raw.days.max() + int(market.cfg.scenarios.steps) <= t  # no day after t is read
    assert np.allclose(raw.pool(alpha, np.inf, np.inf).p, 1 / len(pool))


@pytest.mark.data
def test_pool_truncation_invariance(market, signals):
    day = "2014-10-15"
    j = market.cal.index_of(day)
    t = int(signals.pos[j])
    short = Market.from_panel(market.panel.truncate(market.date(t)), market.cfg)
    a, b = raw_pool(market, t), raw_pool(short, t)
    assert np.allclose(a.week, b.week) and np.allclose(a.sigma, b.sigma) and a.chi_t == b.chi_t
