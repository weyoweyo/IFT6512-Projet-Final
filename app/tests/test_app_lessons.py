"""The teaching figures compute what the study computes, and the words around them say what the data say.

A sentence that states a result without a number («the lowest turnover after SP-CVaR») has its test here:
the texts are written by hand, so nothing else would notice that the results no longer support them.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from lab import DATES, RESULTS, STORE

from spmm.metrics import cvar
from spmm.scenarios import kernel_weights
from spmm_app.content.cards import CARDS
from spmm_app.content.methods import METHODS
from spmm_app.content.setup import LISTS
from spmm_app.ports import STUDY, DecisionRequest, PortError
from spmm_app.services import cards, decisions, experiments, lessons, quoted, reliability, words
from spmm_app.services import results as saved
from spmm_app.views.study import backtest, problem, signals

PERIODS = ("validation", "test")
CALM, STRESS = "2014-01-08", "2015-08-26"


def runs(period: str) -> pd.DataFrame:
    return saved.final_runs(RESULTS, period)


def week_of(date: str, method: str = "SP"):
    """The study's own object for one stored week."""
    STORE.capabilities()
    engine, j = STORE._decision_store().engine(DecisionRequest.of(date, method, STUDY), 1e8)
    return engine.week(j, 1e8, STORE.saved(date, method).start)


# ------------------------------------------------------------------------------ the figures
def test_var_and_cvar_of_five_numbers() -> None:
    loss = np.array([10.0, 1.0, 3.0, 2.0, 4.0])
    assert decisions.tail(loss, 0.8) == pytest.approx((4, 10))
    assert decisions.tail(loss, 0.6) == pytest.approx((3, 7))
    assert decisions.tail(loss, 0.7) == pytest.approx((4, 4 + 6 / 1.5))  # between two losses


@pytest.mark.parametrize("beta", [0.8, 0.9, 0.95, 0.99])
def test_the_cvar_of_a_book_is_the_one_of_the_study(beta: float) -> None:
    for method in METHODS:
        loss = decisions.explain(RESULTS, STRESS, method).loss
        assert decisions.tail(loss, beta)[1] == pytest.approx(cvar(loss, beta), abs=1e-12), method


@pytest.mark.parametrize("date", [CALM, STRESS])
def test_forecast_cost_and_sample_are_those_that_the_models_receive(date: str) -> None:
    week, i = week_of(date), DATES.index(date)
    alpha = week.alpha()
    np.testing.assert_allclose(lessons.forecasts(RESULTS)[i], alpha, rtol=1e-12, atol=1e-15)
    rows, total = lessons.forecast(RESULTS, date, "ES=F")
    place = lessons.tickers(RESULTS).index("ES=F")
    assert total["alpha_bp"] == pytest.approx(1e4 * alpha[place]) and len(rows) == 5
    c = week.inputs().c
    for ticker in ("EWG", "ES=F", "GLD"):
        curve = lessons.cost_curve(RESULTS, date, ticker, 1e8)
        assert curve.constant_bp == pytest.approx(1e4 * c[lessons.tickers(RESULTS).index(ticker)])
    drawn = lessons.sampled(RESULTS, (date,), ("ES=F",))
    np.testing.assert_allclose(drawn.value, week.sample(alpha, 100).R[:, place], atol=1e-12)


def test_the_true_cost_meets_the_constant_one_at_one_percent_of_the_fund() -> None:
    curve = lessons.cost_curve(RESULTS, CALM, "EWG", 1e8)
    real = curve.data[curve.data.series == lessons.COST_SERIES[0]]
    assert np.interp(0.01, real.trade, real.value) == pytest.approx(curve.constant_bp, rel=0.02)
    assert real.value.is_monotonic_increasing and real.trade.iloc[-1] <= curve.cap


def test_the_kernel_drawn_is_the_kernel_of_the_study() -> None:
    drawn = lessons.kernel(15.0, (0.3,))
    want = kernel_weights(np.log(drawn.vix.to_numpy()), np.log(15.0), np.zeros(len(drawn)), 0.3, np.inf)
    np.testing.assert_allclose(drawn.value / drawn.value.sum(), want, atol=1e-12)
    assert list(dict.fromkeys(lessons.kernel(15.0).series))[-1] == "every week alike"


def test_the_two_values_are_the_two_gaps() -> None:
    for date in DATES:
        data, gaps = lessons.information(RESULTS, date)
        ws, rp, eev = data.value
        assert ws <= rp + 1e-6 and rp <= eev + 1e-6
        assert gaps["vss"] == pytest.approx(eev - rp, abs=1e-6)
        assert gaps["evpi"] == pytest.approx(rp - ws, abs=1e-6)


def test_the_periods_follow_each_other_without_a_hole() -> None:
    p = lessons.periods(RESULTS).set_index("period")
    assert list(p.index) == [lessons.BURN_IN, *PERIODS]
    assert p.end["burn-in"] == p.start["validation"] <= p.end["validation"] <= p.start["test"]
    assert p.decisions["validation"] == 365 and (p.decisions > 200).all()


def test_a_small_tree_has_one_decision_for_every_past() -> None:
    nodes, links = lessons.small_tree()
    assert len(nodes) == 1 + 2 + 4 + 8 and len(links) == len(nodes) - 1
    assert nodes.paths.tolist() == [8, 4, 4, 2, 2, 2, 2] + 8 * [1]
    assert links.groupby("from").size().eq(2).all() and links.to.is_unique


@pytest.mark.parametrize("method", METHODS)
def test_a_saved_decision_is_explained_without_a_contradiction(method: str) -> None:
    for date in DATES:
        e = decisions.explain(RESULTS, date, method)
        held = e.positions
        np.testing.assert_allclose(held.after - held.before, held.trade, atol=1e-12)
        assert e.worth.value.iloc[-1] == pytest.approx(e.worth.value.iloc[:-1].sum())
        assert e.limits.after.max() <= 1.03 and len(e.limits) == 24  # B1 may stay above for a week
        assert e.loss.shape == e.broken.shape == (100,)
        assert (e.advice is not None) == (e.cap is not None) == (method == "SP-MS")


def test_a_date_that_is_not_stored_is_an_error() -> None:
    with pytest.raises(PortError, match="not one of the 24 stored dates"):
        decisions.explain(RESULTS, "2020-03-18", "SP")


def test_a_text_with_numbers_is_written_for_a_reader() -> None:
    assert words.percent(-0.0312) == "−3.1%" and words.percent(0.43, 0, sign=True) == "+43%"
    assert words.number(-0.0001, 2) == "0.00" and words.plain(3129.0) == "3,129"
    assert words.minus("2013-01-02 and -5") == "2013-01-02 and −5"


# ------------------------------------------------------------------------------ what the texts claim
def test_what_the_cards_say_of_the_order_of_the_methods() -> None:
    for p in PERIODS:
        order = runs(p).turnover.sort_values().index
        assert list(order[:2]) == ["SP-CVaR", "B3"], "B3: the lowest turnover after SP-CVaR"
        a, b = runs(p).loc["SP-MS"], runs(p).loc["SP-CVaR"]
        assert a.volatility > b.volatility, "SP-MS: with more risk ..."
        assert sum(a[c] for c in cards.COSTS) > sum(b[c] for c in cards.COSTS), "... and higher costs"
    cash = {p: saved.period_facts(RESULTS, p)["cash_annual_return"] for p in PERIODS}
    v, t = (runs(p).net_annual_return for p in PERIODS)
    assert list(v.index[v > cash["validation"]]) == ["B3"], "the only method above cash in validation"
    assert list(t.sort_values(ascending=False).index[:2]) == ["CC", "B3"], "B3 second in the test"
    assert t["B2"] < cash["test"], "B2: less than cash"
    assert all(r["SP-CVaR"] < cash[p] for p, r in zip(PERIODS, (v, t), strict=True))
    assert v["CC"] < v["B3"], "in validation B3 was ahead of CC"
    weekly = RESULTS.table("weekly")
    times = weekly[weekly.run.str.startswith("final")].groupby(["period", "method"]).m_time.median()
    assert all(times[p].idxmax() == "CC" for p in PERIODS), "CC: the slowest of the seven"
    assert all(times[p]["B3"] < 0.01 for p in PERIODS), "B3: a few milliseconds"


def test_who_starts_few_weeks_above_a_limit_in_both_periods() -> None:
    """The third statement of the page on real-world use, and the second answer of the overview."""
    for p in PERIODS:
        above = runs(p).breach_freq
        assert above[["B3", "CC", "SP-CVaR", "SP-MS"]].max() < 0.5 * above[["B1", "B2", "SP"]].min()
    assert runs("test").breach_freq["SP-CVaR"] == 0


def test_what_the_page_on_signals_says_of_the_five_rules() -> None:
    table = RESULTS.table("tables/table2_sleeves")
    before, during = (t.set_index("sleeve") for _, t in table.groupby("period", sort=False))
    assert (before["gross Sharpe"] > 0).sum() == 4 and (before["net Sharpe"] > 0).sum() == 3
    assert list(during.index[during["net Sharpe"] > 0]) == ["BETA"]
    said = " ".join(signals.WEAK.split())
    assert "four of the five rules" in said and "three after them" in said and "only BETA" in said


def test_what_the_cards_say_of_the_saved_decisions() -> None:
    every = {m: [decisions.explain(RESULTS, d, m) for d in DATES] for m in METHODS}
    count = {
        m: np.array([len(e.positions[e.positions.after.abs() > 0]) for e in v]) for m, v in every.items()
    }
    assert np.median(count["B1"]) >= 25, "B1: spread over many instruments"
    more = count["B3"] > np.maximum(count["B2"], count["SP"])
    assert more.mean() > 0.9, "B3: more instruments than B2 and SP"
    share = [(e.limits.after < 0.999).all() for e in every["B3"]]
    assert np.mean(share) > 0.9, "B3: the variance stops the book before the limits on nearly every date"
    bonds = [
        e.positions.after.abs()[e.positions["class"] == "treasury futures"].sum()
        / e.positions.after.abs().sum()
        for e in every["B2"]
    ]
    assert np.median(bonds) > 0.6, "B2: mostly in Treasury futures"
    book = RESULTS.arrays("lab/saved")["book"]
    b2, sp = book[:, METHODS.index("B2")], book[:, METHODS.index("SP")]
    assert (np.abs(b2 - sp).sum(axis=1) < 0.1 * np.abs(sp).sum(axis=1)).all(), "B2 and SP: almost the same"
    assert all(np.abs(STORE.saved(d, "SP-CVaR").from_cash).max() < 1e-9 for d in DATES)
    assert all(e.advice.money.sum() > 0.1 for e in every["SP-MS"]), "SP-MS: the tree invests on each date"
    w = saved.weekly(RESULTS, "test", ["SP-MS"])
    in_cash = w[w[[f"m_ms_a{k}" for k in range(5)]].abs().sum(axis=1) < 1e-6]
    assert len(in_cash) > 0.4 * len(w) and np.allclose(in_cash.m_leverage_cap, 0.05)


def test_what_the_card_of_the_tree_says_of_other_draws() -> None:
    f = experiments.stages_facts(RESULTS)
    assert f["other_draws"] == f["other_draws_where_3_beats_4"] == 4
    span = reliability.draw_ranges(RESULTS)
    assert (span.high - span.low).idxmax() == "SP-MS", "it depends on the draw more than any other method"
    assert "more than for any other method." in " ".join(CARDS["SP-MS"].judged.weaknesses)


def test_what_the_page_on_the_algorithms_says() -> None:
    from spmm_app.views.study import solving

    f = experiments.algorithm_facts(RESULTS)
    every = experiments.runs_of_algorithms(RESULTS, "As in the report")
    wrong = every[every.state == experiments.STATES["Wrong"]]
    assert len(wrong) == f["ph_wrong"] and wrong.row.str.startswith("PH adaptive").all()
    assert "all with the adaptive rule" in " ".join(solving.FOUND.split())
    assert (every[every.row == "SDDP"].state == experiments.STATES["Optimal"]).all()


def test_the_log_of_the_trials_adds_up() -> None:
    said = quoted.selection(RESULTS)
    assert int(said["choose_runs"]) + int(said["draw_runs"]) == int(said["trials"])
    assert float(said["best"]) < float(said["by_luck"]) and said["best_method"] == "B3"


def test_most_choices_lie_at_the_edge_of_their_list() -> None:
    chosen = RESULTS.manifest().settings
    edge = [chosen[k] in (values[0], values[-1]) for k, (_, values) in LISTS.items()]
    assert np.mean(edge) > 0.5 and "Most of the chosen values lie at the edge" in backtest.EDGE


def test_no_ratio_is_shown_to_be_above_zero() -> None:
    said = quoted.honest(RESULTS)
    assert said["ratios_above"] == "None" and said["ratios"] == "14" and said["pairs_of_methods"] == "21"
    assert float(said["p_smallest"]) > 0.05 and float(said["p_cc_b3"]) > 0.05


def test_gold_keeps_a_very_bad_week_in_its_calm_sample() -> None:
    drawn = lessons.sampled(RESULTS, (CALM, STRESS), ("ES=F", "GLD"))
    low = drawn.groupby(["row", "series"], sort=False).value.min().unstack()
    calm, stress = low.columns
    assert low[calm]["GLD"] < 1.5 * low[stress]["GLD"] < 0
    spread = drawn[drawn.row == "ES=F"].groupby("series", sort=False).value.std()
    assert spread[stress] > 3 * spread[calm]


def test_the_small_example_of_the_problem_page() -> None:
    """Positions of 3, a fall of 10%, volatility doubled."""
    positions, fund = 3 * 0.9, 1 - 3 * 0.1
    assert (round(positions, 1), round(fund, 1)) == (2.7, 0.7)
    assert 3.8 < positions / fund < 3.9 and "almost 3.9 times" in problem.STEPS[1][1]
    sale = 1 - (4 / 2) * fund / positions
    assert 0.45 < sale < 0.55 and "About half" in problem.STEPS[3][1]
