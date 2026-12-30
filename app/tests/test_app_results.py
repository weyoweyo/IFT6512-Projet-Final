"""The tables behind the results pages, against the study's own measures and settings."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from spmm.metrics import cvar
from spmm.scenarios import weighted_var
from spmm_app import wiring
from spmm_app.content.methods import METHODS
from spmm_app.services import results as saved

REPO = Path(__file__).resolve().parents[2]
RESULTS = wiring.results()
PERIODS = ("validation", "test")
BOTH = pytest.mark.parametrize("period", PERIODS)


def test_the_limits_drawn_are_those_of_the_study() -> None:
    limits = yaml.safe_load((REPO / "config.yaml").read_text(encoding="utf-8"))["limits"]
    assert saved.LEVERAGE_LIMIT == limits["leverage"]
    assert saved.CAPITAL_LIMIT == pytest.approx(1 - limits["c_min"])


@BOTH
def test_wealth_and_drawdown_end_at_the_measures_of_the_run(period: str) -> None:
    runs = saved.final_runs(RESULTS, period)
    value = saved.wealth(RESULTS, period, METHODS).groupby("method").value
    fall = saved.drawdown(RESULTS, period, METHODS).groupby("method").value.min()
    assert (value.first() == 1).all()
    for m in METHODS:
        yearly = value.last()[m] ** (52 / runs.weeks[m]) - 1
        assert yearly == pytest.approx(runs.net_annual_return[m], abs=1e-10)
        assert -fall[m] == pytest.approx(runs.max_drawdown[m], abs=1e-10)
    cash = value.last()["cash"] ** (52 / runs.weeks.iloc[0]) - 1
    assert cash == pytest.approx(saved.period_facts(RESULTS, period)["cash_annual_return"], abs=1e-10)


@BOTH
def test_the_scoreboard_adds_up(period: str) -> None:
    board = saved.scoreboard(RESULTS, period, METHODS).set_index("method")
    assert list(board.index) == list(METHODS)
    cash = saved.period_facts(RESULTS, period)["cash_annual_return"]
    np.testing.assert_allclose(board["return"] - board.excess, cash, atol=1e-12)
    parts = saved.cost_parts(RESULTS, period, METHODS)
    total = parts[parts.part == "total"].set_index("method").value
    np.testing.assert_allclose(1e4 * board.costs, total.loc[board.index], rtol=1e-12)
    assert ((board.low < board.sharpe) & (board.sharpe < board.high)).all()


@BOTH
def test_the_bridge_ends_at_the_change_of_the_nav(period: str) -> None:
    daily = RESULTS.table("daily")
    for m in METHODS:
        d = daily[(daily.period == period) & (daily.method == m)]
        years = saved.final_runs(RESULTS, period).weeks[m] / 52
        change = 1e4 * (d.nav.iloc[-1] - d.nav.iloc[0]) / d.nav.mean() / years
        steps = saved.bridge(RESULTS, period, m)
        # the first trade is paid before the first NAV of the account is written: up to one basis point
        assert steps[steps.kind == "change"].value.sum() == pytest.approx(change, abs=1.5), m
        assert steps.value.iloc[-1] == pytest.approx(change, abs=1e-6)


@BOTH
def test_the_grey_bands_hold_every_stress_week_and_no_other(period: str) -> None:
    w = saved.weekly(RESULTS, period, ["B1"])
    bands = saved.stress_bands(RESULTS, period)
    inside = np.zeros(len(w), bool)
    for start, end in zip(bands.start, bands.end, strict=True):
        inside |= ((w.exe_date >= start) & (w.exe_date < end)).to_numpy()
    last = w.index[-1]  # the last week ends with the period
    assert (inside[:-1] == (w.regime == 1).to_numpy()[:-1]).all(), last
    assert (w.regime == 1).sum() == saved.period_facts(RESULTS, period)["stress_decisions"]


@BOTH
def test_tail_numbers_follow_the_definitions_of_the_study(period: str) -> None:
    for m in METHODS:
        r = saved.weekly_returns(RESULTS, period, m).to_numpy()
        var, tail = saved.sample_var(r)
        n = len(r)
        assert var == pytest.approx(weighted_var(-r, np.full(n, 1 / n), 0.95), abs=1e-15)
        assert tail == {364: 19, 356: 18}[n]
        assert cvar(-r) == pytest.approx(saved.final_runs(RESULTS, period).cvar95[m], abs=1e-12)


@BOTH
def test_calm_and_stress_weeks_are_all_the_weeks(period: str) -> None:
    calm, stress = (saved.by_market_state(RESULTS, period, METHODS, s) for s in (False, True))
    runs = saved.final_runs(RESULTS, period)
    assert (calm.weeks + stress.weeks == runs.weeks.to_numpy()).all()
    mean = (calm.value * calm.weeks + stress.value * stress.weeks) / (calm.weeks + stress.weeks)
    np.testing.assert_allclose(mean, 1e4 * runs.mean_excess, atol=1e-8)


@BOTH
def test_weeks_above_a_limit_agree_with_the_list_of_limits(period: str) -> None:
    above = saved.weeks_above_a_limit(RESULTS, period, METHODS).set_index("method")
    broken = saved.limits_broken(RESULTS, period, METHODS)
    for m in METHODS:
        shares = broken[broken.method == m].value
        assert shares.max() <= above.value[m] + 1e-9 <= shares.sum() + 2e-9, m
    assert (above.more_than_5pct_above <= above.value).all()


@BOTH
def test_the_var_check_counts_the_weeks_of_its_chart(period: str) -> None:
    share = saved.var_check(RESULTS, period, METHODS).set_index("method").value
    assert list(share.index) == ["SP", "SP-CVaR", "SP-MS"]
    for m in share.index:
        data = saved.losses_and_var(RESULTS, period, m)
        assert 100 * data.exceeds.mean() == pytest.approx(share[m], abs=1e-9)


def test_costs_paid_only_grow_and_the_year_table_holds_cash() -> None:
    for period in PERIODS:
        paid = saved.cumulative_cost(RESULTS, period, METHODS)
        assert (paid.groupby("method").value.diff().dropna() >= -1e-12).all()
        years = saved.yearly(RESULTS, period, ["SP"])
        assert set(years.method) == {"SP", "cash"} and not years.duplicated(["year", "method"]).any()


def test_weeks_almost_in_cash_hold_the_empty_ones() -> None:
    for period in PERIODS:
        share = saved.weeks_almost_in_cash(RESULTS, period)
        assert (share >= saved.final_runs(RESULTS, period).empty_share).all()
    # from late August 2023 the trees advise SP-MS to take almost no risk
    assert saved.weeks_almost_in_cash(RESULTS, "test")["SP-MS"] == pytest.approx(163 / 356)
    assert saved.weeks_almost_in_cash(RESULTS, "test")["SP"] == 0


def test_a_filter_keeps_the_fixed_order() -> None:
    board = saved.scoreboard(RESULTS, "test", ["SP-MS", "B2"])
    assert list(board.method) == ["B2", "SP-MS"]
    assert isinstance(board, pd.DataFrame)
