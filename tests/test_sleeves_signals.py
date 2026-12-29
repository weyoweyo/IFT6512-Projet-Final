"""Specs 03-08: ranks, holdings, IC, alpha and the five sleeves."""

from __future__ import annotations

import numpy as np
import pytest

from spmm.signals import Signals, shrink_ic
from spmm.sleeves import beta, carry, country, sector, trend
from spmm.sleeves.common import grank, risk_adjusted_return, risk_budget, sleeve_holdings
from spmm.universe import N


# ----------------------------------------------------------------------------- spec 03
@pytest.mark.parametrize(
    "m, expected",
    [
        (4, [-1.150, -0.319, 0.319, 1.150]),
        (9, [-1.593, -0.967, -0.589, -0.282, 0.0, 0.282, 0.589, 0.967, 1.593]),
        (11, [-1.691, -1.097, -0.748, -0.473, -0.230, 0.0, 0.230, 0.473, 0.748, 1.097, 1.691]),
    ],
)
def test_gaussian_ranks(m, expected):
    assert np.allclose(grank(np.arange(1.0, m + 1)), expected, atol=5e-4)


def test_ranks_ties_and_missing():
    z = grank(np.array([1.0, 2.0, 2.0, np.nan, 3.0]))
    assert np.isnan(z[3]) and z[1] == z[2] == 0.0
    assert z[0] == -z[4]
    assert np.isnan(grank(np.array([1.0, np.nan]))).all()
    assert grank(np.array([0.1 + 0.2, 0.3]))[0] == grank(np.array([0.1 + 0.2, 0.3]))[1]  # float noise ties


def test_holdings_golden():
    C = np.array([[1, 0.5], [0.5, 1]])
    s = np.array([0.20, 0.10])
    h = sleeve_holdings(np.array([1.0, -1.0]), s, C)
    assert np.allclose(h, [0.5, -1.0])
    Sig = np.outer(s, s) * C
    assert np.sqrt(h @ Sig @ h) == pytest.approx(0.10)
    assert (np.abs(h) * s / 0.15).sum() == pytest.approx(1.3333, abs=5e-5)


def test_pooled_slope_and_shrinkage():
    z, y = np.array([1.0, -1.0, 2.0]), np.array([0.1, 0.0, 0.3])
    assert (z * y).sum() / (z * z).sum() == pytest.approx(0.11667, abs=5e-6)
    raw = np.array([0.05, 0.02, 0.02, 0.0, 0.01])  # mean 0.02
    assert shrink_ic(raw, 260, 520)[0] == pytest.approx(0.03)
    assert (shrink_ic(np.array([-0.5, 0.0]), 10, 520) >= 0).all()


def test_alpha_and_mu_golden():
    J = 1
    Z = np.zeros((J, 5, 30))
    Z[0, 0, 0] = 1.5
    sig = np.zeros((J, 30))
    sig[0, 0] = 0.02
    IC = np.zeros((J, 5))
    IC[0, 0] = 0.03
    s = Signals.__new__(Signals)
    s.Z, s.sig_hat, s.IC = Z, sig, IC
    a = s.alpha(0, 0.5)
    assert a[0] == pytest.approx(0.00045)
    assert np.count_nonzero(a) == 1
    # sleeve mean of the two-instrument example: mu = theta IC (0.10/sqrt 52) Z'CZ... = 0.000416
    C = np.array([[1, 0.5], [0.5, 1]])
    sa = np.array([0.20, 0.10])
    h = sleeve_holdings(np.array([1.0, -1.0]), sa, C)
    s.Z = np.zeros((1, 5, 30))
    s.Z[0, 0, :2] = [1.0, -1.0]
    s.sig_hat = np.zeros((1, 30))
    s.sig_hat[0, :2] = sa / np.sqrt(52)
    s.h = np.zeros((1, 5, 30))
    s.h[0, 0, :2] = h
    assert s.mu(0, 0.5)[0] == pytest.approx(0.000416, abs=5e-7)


# ----------------------------------------------------------------------------- spec 04
def test_beta_identity_scores():
    Z = beta.score(np.eye(N), np.ones(N, bool))
    vals = np.unique(Z[beta.UNIV].round(4))
    assert np.allclose(vals, [0.7977, 1.0801, 1.3229])
    assert np.all(Z[np.setdiff1d(np.arange(N), beta.UNIV)] == 0)


@pytest.mark.parametrize(
    "C, b, y",
    [
        (np.array([[1, 0.5], [0.5, 1]]), np.array([0.5, 0.5]), [0.57735, 0.57735]),
        (np.eye(2), np.array([0.75, 0.25]), [0.866025, 0.5]),
        (
            np.array([[1, 0.5, 0], [0.5, 1, 0], [0, 0, 1.0]]),
            np.array([0.25, 0.25, 0.5]),
            [0.408248, 0.408248, 0.707107],
        ),
    ],
)
def test_risk_budget_golden(C, b, y):
    sol, _ = risk_budget(C, b)
    assert np.allclose(sol, y, atol=1e-6)
    assert np.allclose(sol * (C @ sol), b, atol=1e-8)


def test_three_asset_scores():
    C = np.array([[1, 0.5, 0], [0.5, 1, 0], [0, 0, 1.0]])
    y, _ = risk_budget(C, np.array([0.25, 0.25, 0.5]))
    assert np.allclose(y / np.sqrt(np.mean(y * y)), [0.774597, 0.774597, 1.341641], atol=1e-6)


# ----------------------------------------------------------------------------- spec 05
def _constant_cs(e, days=253):
    cs = np.zeros((days, N))
    cs[:] = (np.arange(days) * e)[:, None]
    return cs


@pytest.mark.parametrize("e, z", [(0.1, 1.1860), (0.2, 2.0), (-0.05, -0.5930)])
def test_trend_golden(e, z):
    cs = _constant_cs(e)
    Z = trend.score(cs, 252, norm=trend.normaliser())
    assert Z[trend.UNIV] == pytest.approx(np.full(len(trend.UNIV), z), abs=5e-5)
    assert np.all(np.delete(Z, trend.UNIV) == 0)


def test_trend_normaliser_and_null_sd():
    assert trend.normaliser() == pytest.approx(0.798057, abs=5e-7)
    e = np.random.default_rng(3).standard_normal((10_000, N))
    cs = np.cumsum(e, axis=0)
    raw = []
    for t in range(252, 10_000, 5):
        m = sum(risk_adjusted_return(cs, t, 0, h) for h in (21, 63, 252))
        raw.append(m[:12] / (3 * trend.normaliser()))
    assert np.std(np.concatenate(raw)) == pytest.approx(1.0, rel=0.03)


# ----------------------------------------------------------------------------- spec 06
def test_treasury_carry_golden():
    c = carry.treasury_carry(np.array([0.030]), np.array([0.020]), np.array([0.029]), 7.0, 0.25)
    assert c[0] == pytest.approx(0.0370)
    assert 0.86 * c[0] == pytest.approx(0.0318, abs=5e-5)


def test_roll_yield_golden_and_non_positive_price():
    import pandas as pd

    ry = carry.roll_yield(pd.Series([0.0, -0.30]), pd.Series([1.0, np.exp(-0.10)]), 1)
    assert ry.iloc[1] == pytest.approx(-0.20)
    lf_bad = carry.roll_yield(pd.Series([0.0, 0.0, 0.0]), pd.Series([2.0, -37.63, 2.0]), 1)
    assert lf_bad.iloc[1] == pytest.approx(0.0)  # the negative price is replaced by the last positive one


def test_carry_rank_golden():
    q = np.array([0.3, -0.1, 0.0, 0.8])
    assert np.allclose(grank(q), [0.319, -1.150, -0.319, 1.150], atol=5e-4)


def test_carry_scores_sum_to_zero_per_class():
    rng = np.random.default_rng(4)
    Z = carry.score(rng.standard_normal(N), np.full(N, 0.2))
    for members in carry._CLASS_IX:
        assert Z[members].sum() == pytest.approx(0.0, abs=1e-12)


# ----------------------------------------------------------------------------- specs 07, 08
def test_country_and_sector_golden():
    cs = np.zeros((1300, N))
    t = 1299
    cs[t - 21], cs[t - 252], cs[t - 1260] = 12.0, 8.0, 20.0
    assert risk_adjusted_return(cs, t, 21, 252)[0] == pytest.approx(4 / np.sqrt(231), abs=5e-6)
    assert risk_adjusted_return(cs, t, 252, 1260)[0] == pytest.approx(-12 / np.sqrt(1008), abs=5e-6)
    m = np.arange(1.0, 12.0)
    assert np.allclose(country.combine(m, -m), 0.0)  # exact opposite ranks
    v = m.copy()
    v[3] = np.nan
    assert country.combine(m, v)[3] == pytest.approx(
        grank(np.where(np.isnan(v), grank(m), 0.5 * (grank(m) + grank(v))))[3]
    )


@pytest.mark.data
def test_sleeve_scores_on_real_data(market, signals):
    from spmm.universe import UNIVERSE, idx

    rng = np.random.default_rng(5)
    for j in rng.choice(np.arange(60, len(signals)), 5, replace=False):
        Z = signals.Z[j]
        for k, name in enumerate(("BETA", "TREND", "CARRY", "COUNTRY", "SECTOR")):
            outside = np.setdiff1d(np.arange(N), idx(UNIVERSE[name]))
            assert np.all(Z[k, outside] == 0), name
        assert np.all((Z[0] >= 0) & (Z[0] <= 2))
        for k, name in ((3, "COUNTRY"), (4, "SECTOR")):
            z = Z[k, idx(UNIVERSE[name])]
            if len(np.unique(z)) == len(z):  # zero sum holds when there are no ties
                assert z.sum() == pytest.approx(0.0, abs=1e-9), name
        t = int(signals.pos[j])
        assert np.allclose(sector.score(market.risk.cs, t), Z[4])


@pytest.mark.data
def test_ic_has_no_look_ahead(market, signals):
    cfg = market.cfg
    J = len(signals) - 10
    Rw = signals.Rw.copy()
    Rw[J - 1 :] = np.random.default_rng(6).standard_normal(Rw[J - 1 :].shape)
    SH = signals.sig_hat
    _, IC, _ = Signals._information_coefficients(market.cal, signals.Z, Rw, SH, cfg)
    assert np.allclose(IC[J], signals.IC[J])
