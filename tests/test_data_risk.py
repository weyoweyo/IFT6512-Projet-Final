"""Specs 01 and 02: returns, calendar, EWMA, floor and Ledoit-Wolf."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.covariance import LedoitWolf

from spmm.config import default_config
from spmm.data.calendar import VALIDATION, decision_days
from spmm.data.panel import VaultError, daily_rf, load_panel
from spmm.risk import RiskModel, ewma_variance, ledoit_wolf_correlation


# ----------------------------------------------------------------------------- spec 01
def test_decision_day_moves_before_a_wednesday_holiday():
    days = pd.bdate_range("2018-12-03", "2018-12-07").drop(pd.Timestamp("2018-12-05"))
    assert list(decision_days(days, "2018-12-01", "2018-12-31")) == [pd.Timestamp("2018-12-04")]


def test_decision_day_is_wednesday_in_a_normal_week():
    days = pd.bdate_range("2019-11-25", "2019-11-29").drop(pd.Timestamp("2019-11-28"))
    assert list(decision_days(days, "2019-11-01", "2019-12-31")) == [pd.Timestamp("2019-11-27")]


def test_bill_rate_golden():
    dates = pd.bdate_range("2019-01-01", periods=21)
    rf = daily_rf(pd.Series([0.21], index=pd.PeriodIndex(["2019-01"], freq="M")), dates)
    assert rf.iloc[0] == pytest.approx(0.00009990, abs=5e-9)
    assert 50.60 / 50.00 - 1 - rf.iloc[0] == pytest.approx(0.0119001, abs=1e-7)


@pytest.mark.data
def test_calendar_examples_and_counts(market):
    cal = market.cal
    assert cal.decision[cal.index_of("2018-12-04")] == pd.Timestamp("2018-12-04")
    assert market.date(cal.exe_pos[cal.index_of("2018-12-04")]) == pd.Timestamp("2018-12-06")
    assert market.date(cal.exe_pos[cal.index_of("2019-11-27")]) == pd.Timestamp("2019-11-29")
    assert len(cal.traded(VALIDATION)) == 365
    assert len(cal.weeks(VALIDATION)) == 364


@pytest.mark.data
def test_vault(market):
    cfg = default_config()
    assert market.panel.dates[-1] <= pd.Timestamp(cfg.periods.validation_end)
    assert not market.allow_test
    with pytest.raises(VaultError):
        from spmm.data.panel import check_vault

        long = market.panel.dates.append(pd.DatetimeIndex([pd.Timestamp("2020-01-02")]))

        class Fake:
            dates = long

        check_vault(Fake, cfg, allow_test=False)
    assert load_panel(cfg).dates[-1] == market.panel.dates[-1]


# ----------------------------------------------------------------------------- spec 02
def test_ewma_step_golden():
    # warm-up of one day whose variance is 0.0001 is not possible with np.var of a single value,
    # so start from two returns with variance 0.0001 and check the update itself.
    r = np.array([[0.01], [-0.01], [0.02], [0.0]])
    v = ewma_variance(r, 0.94, warmup=2)
    assert v[2, 0] == pytest.approx(0.94 * 0.0001 + 0.06 * 0.01**2)
    v3 = 0.94 * v[2, 0] + 0.06 * 0.02**2
    assert v[3, 0] == pytest.approx(v3)
    assert np.isnan(v[:2, 0]).all()
    # the spec 02 numbers: 0.94 * 0.0001 + 0.06 * 0.02^2
    s = np.sqrt(0.94 * 0.0001 + 0.06 * 0.02**2)
    assert s == pytest.approx(0.010863, abs=5e-7)
    assert np.sqrt(5) * s == pytest.approx(0.024290, abs=5e-7)


def test_volatility_floor():
    cfg = default_config()
    rng = np.random.default_rng(0)
    r = 0.005 * rng.standard_normal((400, 1))
    r[300:] = 0.0005 * rng.standard_normal((100, 1))  # volatility collapses
    rm = RiskModel.build(r, cfg)
    med = pd.Series(rm.sig[:, 0]).expanding(min_periods=int(cfg.vol.floor_min_days)).median().to_numpy()
    floor = np.sqrt(5) * float(cfg.vol.floor_median_share) * med
    late = slice(380, 400)
    assert np.allclose(rm.sig_hat[late, 0], np.maximum(floor[late], np.sqrt(5) * rm.sig_next[late, 0]))
    assert (rm.sig_hat[late, 0] > np.sqrt(5) * rm.sig_next[late, 0]).all()


def test_ledoit_wolf_matches_sklearn():
    rng = np.random.default_rng(1)
    E = rng.standard_normal((504, 30)) @ rng.standard_normal((30, 30)) * 0.1
    C, k = ledoit_wolf_correlation(E)
    lw = LedoitWolf(assume_centered=False).fit(E)
    S = lw.covariance_
    d = np.sqrt(np.diag(S))
    assert k == pytest.approx(lw.shrinkage_, abs=1e-10)
    assert np.allclose(C, S / np.outer(d, d), atol=1e-10)
    assert 0 <= k <= 1
    assert np.allclose(np.diag(C), 1.0)
    assert np.linalg.eigvalsh(C).min() > 0


def test_uncorrelated_limit():
    E = np.random.default_rng(2).standard_normal((504, 30))
    C, _ = ledoit_wolf_correlation(E)
    assert np.abs(C - np.eye(30)).max() < 0.15


@pytest.mark.data
def test_sigma_hat_defined_from_first_ic_week(market, signals):
    first = pd.Timestamp(default_config().periods.first_ic_week)
    for t in signals.pos:
        if market.date(t) >= first:
            assert not np.isnan(market.risk.sig_hat[t]).any(), market.date(t)


@pytest.mark.data
def test_risk_truncation_invariance(market):
    cfg = default_config()
    t = int(market.cal.dec_pos[market.cal.index_of("2015-08-26")])
    short = RiskModel.build(market.panel.r[: t + 1], cfg)
    assert np.allclose(short.sig_hat[t], market.risk.sig_hat[t], equal_nan=True)
    assert np.allclose(short.cs[t], market.risk.cs[t], equal_nan=True)
    C1, _ = short.correlation(t, int(cfg.cov.window))
    C2, _ = market.risk.correlation(t, int(cfg.cov.window))
    assert np.allclose(C1, C2)
