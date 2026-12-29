"""Spec 14: accounting goldens and the honesty checks of the backtest."""

from __future__ import annotations

import numpy as np
import pytest

from spmm import backtest as bt
from spmm.data.calendar import TEST, VALIDATION
from spmm.data.panel import VaultError
from spmm.methods import METHODS, Engine, decision_sleeve_returns, make
from spmm.signals import Signals


def test_accounting_golden():
    nav, N, rf = 100.0, np.array([50.0, -100.0]), 0.0001
    etf = np.array([True, False])
    pnl, N, _ = bt.accrue(nav, N, np.array([0.01, 0.005]), rf, etf)
    nav += pnl
    assert pnl == pytest.approx(0.0100) and nav == pytest.approx(100.0100)
    assert N == pytest.approx([50.505, -100.5])
    pnl, N, _ = bt.accrue(nav, N, np.array([-0.02, 0.01]), rf, etf)
    nav += pnl
    assert pnl == pytest.approx(-2.0051, abs=5e-5) and nav == pytest.approx(98.0049, abs=5e-5)
    assert N == pytest.approx([49.5, -101.505])


def _reconciles(res):
    d = res.daily
    parts = d.pnl - d.short_fee - d.roll_cost - d.trade_spread_fee - d.trade_impact
    return float((d.nav.diff() - parts).iloc[1:].abs().max())


@pytest.mark.data
def test_zero_book_grows_at_the_bill_rate(engine, market):
    res = bt.run(engine, make("ZERO"), VALIDATION, max_weeks=6)
    d = res.daily
    rf = market.panel.rf[d.day.to_numpy()]
    assert np.allclose(d.nav.to_numpy()[1:], d.nav.to_numpy()[:-1] * (1 + rf[1:]), rtol=0, atol=1e-6)
    assert (d.trade_spread_fee == 0).all() and (d.trade_impact == 0).all()


@pytest.mark.data
def test_reconciliation_and_determinism(engine):
    a = bt.run(engine, make("B1"), VALIDATION, max_weeks=8)
    b = bt.run(engine, make("B1"), VALIDATION, max_weeks=8)
    assert _reconciles(a) < 1e-6
    assert np.array_equal(a.daily.nav.to_numpy(), b.daily.nav.to_numpy())
    assert a.weekly.turnover.iloc[0] > 0


@pytest.mark.data
def test_state_hand_over(engine, tmp_path):
    a = bt.run(engine, make("B1"), VALIDATION, max_weeks=3)
    a.save(tmp_path / "b1")
    back = bt.BacktestResult.load(tmp_path / "b1")
    assert np.array_equal(back.state.N, a.state.N) and back.state.nav == a.state.nav
    assert back.daily.nav.equals(a.daily.nav)


@pytest.mark.data
def test_sp_ms_state_survives_the_hand_over(engine, tmp_path):
    """The test run starts SP-MS from its saved validation state (I22): it must reload as it was."""
    a = bt.run(engine, make("SP-MS"), VALIDATION, max_weeks=2)
    a.save(tmp_path / "spms")
    state = bt.BacktestResult.load(tmp_path / "spms").state.method_state
    assert state == a.state.method_state  # nothing came back as a string
    j = state["ms_j"]
    sr, cash = decision_sleeve_returns(engine.signals, engine.market, j, j + 1)
    assert np.isfinite(sr).all() and np.isfinite(cash)
    sr2, cash2 = decision_sleeve_returns(engine.signals, engine.market, str(j), j + 1)  # old states
    assert np.array_equal(sr, sr2) and cash == cash2


@pytest.mark.data
def test_doubling_costs_never_helps(market, engine):
    cfg2 = market.cfg.override(costs={"cost_multiplier": 2.0})
    m2 = type(market).from_panel(market.panel, cfg2)
    eng2 = Engine(m2, Signals.build(m2))
    one = bt.run(engine, make("B1"), VALIDATION, max_weeks=8)
    two = bt.run(eng2, make("B1"), VALIDATION, max_weeks=8)
    assert two.daily.nav.iloc[-1] <= one.daily.nav.iloc[-1]


@pytest.mark.data
def test_vault_blocks_the_test_period(engine):
    with pytest.raises(VaultError):
        bt.run(engine, make("ZERO"), TEST, max_weeks=1)


@pytest.mark.data
def test_ledger_first(engine):
    def missing():
        raise RuntimeError("no ledger line")

    with pytest.raises(RuntimeError, match="no ledger line"):
        bt.run(engine, make("ZERO"), VALIDATION, max_weeks=1, check_ledger=missing)


@pytest.mark.data
@pytest.mark.slow
def test_limits_after_the_solve(engine):
    for name in METHODS:
        w = bt.run(engine, make(name), VALIDATION, max_weeks=3).weekly
        calm = ~w.breach
        assert (w.usage_max_target[calm] <= 1 + 1e-6).all(), name
        if "m_slack_today" in w:
            assert (w.m_slack_today[calm].abs() <= 1e-7).all(), name


@pytest.mark.data
@pytest.mark.slow
def test_no_look_ahead(market, signals, engine):
    """The book chosen at t_j is the same when every row after t_j is removed.

    With the default CVaR weights, SP-CVaR and SP-MS hold nothing on these dates: equal books would
    prove nothing. So these two are also solved without the CVaR terms, and every method must have
    compared a book that is not empty.
    """
    val = market.cal.traded(VALIDATION)
    picks = np.random.default_rng(9).choice(val[:-2], 5, replace=False)
    opened = engine.settings.with_(lam=0.0, lam_ms=0.0)
    engine_opened = Engine(market, signals, opened)
    largest = dict.fromkeys(METHODS, 0.0)
    for j in picks:
        t = int(signals.pos[j])
        short = type(market).from_panel(market.panel.truncate(market.date(t)), market.cfg)
        signals_s = Signals.build(short)
        eng_s, eng_s_opened = Engine(short, signals_s), Engine(short, signals_s, opened)
        x0 = np.zeros(30)
        cases = [(name, engine, eng_s) for name in METHODS]
        cases += [(name, engine_opened, eng_s_opened) for name in ("SP-CVaR", "SP-MS")]
        for name, whole, until_t in cases:
            full = make(name).solve(whole.week(j, 1e8, x0, {})).x
            cut = make(name).solve(until_t.week(j, 1e8, x0, {})).x
            assert np.allclose(full, cut, atol=1e-9), (name, str(market.date(t).date()))
            largest[name] = max(largest[name], float(np.abs(full).sum()))
    assert min(largest.values()) > 0.1, largest
