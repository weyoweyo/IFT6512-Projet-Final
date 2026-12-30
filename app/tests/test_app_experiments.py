"""The experiments, the books and the reliability page: against the report's own sentences and numbers.

The pages write their conclusions from the bundle. Here the same facts are put back into the words
of ``reports/main.tex``: a number that differs from the report, or from the study, fails.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from spmm_app import wiring
from spmm_app.content.methods import METHODS
from spmm_app.services import books, experiments, reliability
from spmm_app.services import results as saved

REPO = Path(__file__).resolve().parents[2]
RESULTS = wiring.results()
PERIODS = ("validation", "test")
BOTH = pytest.mark.parametrize("period", PERIODS)


def _plain(tex: str) -> str:
    """The text of the report without its mark-up, on one line."""
    tex = re.sub(r"(?<!\\)%.*", "", tex)
    for old, new in ((r"\%", "%"), (r"\bp{}", " bp"), (r"\bp", " bp"), ("{,}", ","), ("~", " "), ("$", "")):
        tex = tex.replace(old, new)
    tex = re.sub(r"\\(textbf|emph|text|textit)\{([^{}]*)\}", r"\2", tex)
    return re.sub(r"\s+", " ", tex)


REPORT = _plain((REPO / "reports" / "main.tex").read_text(encoding="utf-8"))


def in_report(*sentences: str) -> None:
    missing = [s for s in sentences if s not in REPORT]
    assert not missing, missing


def test_the_check_of_sentences_can_fail() -> None:
    in_report("SDDP converges on every tree")
    with pytest.raises(AssertionError):
        in_report("SDDP converges on no tree")


# ------------------------------------------------------------------------------ the experiments
def test_chance_constraint_says_what_the_report_says() -> None:
    f = experiments.chance_facts(RESULTS)
    a, b = f["dates_above"]["A"], f["dates_above"]["B"]
    fast, slow = f["seconds"]["A"]
    in_report(
        f"with probability {f['plain']['calm']:.0%} on calm dates and {f['plain']['stress']:.0%} on stress "
        "dates",
        rf"on {a[0]}, {a[1]} and {a[2]} of the {f['dates']} dates (for \varepsilon=1%, 5% and 10%), "
        f"Form B on {b[0]}, {b[1]} and {b[2]}",
        f"on average at most {f['largest_mean_cost_bp']:.1f} bp of NAV per week",
        f"Form A takes {fast:.1f} to {slow:.1f} seconds, Form B {f['seconds']['B'][1]:.2f} seconds",
    )
    rows = experiments.chance_rows(RESULTS)
    assert len(rows) == 6 * 24 and set(rows.series) == set(experiments.KINDS)
    calm = RESULTS.table("exp_chance").drop_duplicates("date").set_index("date").kind.eq("calm")
    named = rows.drop_duplicates("each").set_index("each").series.eq("calm dates")
    assert named.sum() == calm.sum() == 12


def test_sample_size_says_what_the_report_says() -> None:
    f = experiments.sample_facts(RESULTS)
    v = {n: f"{x:.1f}" for n, x in f["reports"].items()}
    in_report(
        rf"\hat v_N={v[100]} bp at N=100",
        f"Its book really costs {f['costs'][100]:.0f} bp on the whole pool",
        f"{v[250]}, {v[500]}, {v[1000]} and {f['reports'][2000]:.2f} bp for N=250 to 2,000",
        f"N={f['chosen']}, mean-matched",
    )
    assert f["largest_matched_gap"] < 1e-9  # "the gap is zero at every N"
    drawn = experiments.sample_size(RESULTS)
    assert (drawn[drawn.series == experiments.MATCHED].value == 0).all()


def test_value_of_scenarios_says_what_the_report_says() -> None:
    f = experiments.value_facts(RESULTS)
    low, high = f["vss_lam_range"]
    in_report(
        f"above 0.01 bp in only {f['vss_share_above']:.0%} of weeks",
        f"holds in all {f['ordered_weeks']} weeks",
        f"their weekly returns have a correlation of {f['correlation']:.3f}",
        f"is {f['vss_lam_mean']:.0f} bp per week on average ({low:.0f} to {high:.0f} bp in 90% of the weeks)",
        f"about {round(f['evpi_mean'], -1):.0f} bp per week",
    )
    assert abs(f["vss_median"]) < 1e-9
    size = experiments.value_by_size(RESULTS).set_index(["fund", "dates"]).forced
    calm, stress = size["$100 million", "calm"], size["$100 million", "stress"]
    in_report(f"needs one in {calm:.0%} of calm scenarios and {stress:.0%} of stress scenarios")
    assert (size["$5 billion"] == 0).all()


def test_risk_aversion_says_what_the_report_says() -> None:
    f = experiments.aversion_facts(RESULTS)
    vol, lev = f["volatility"], f["leverage_by_year"]
    in_report(
        rf"from {vol[0.0]:.0%} (\lambda=0) to {vol[0.02]:.0%} (\lambda=0.02) and {vol[0.05]:.1%} "
        r"(\lambda=0.05)",
        f"its mean leverage was about {lev[2013]:.0f} in 2013 and 2014, and only {lev[2019]:.1f} in 2019",
    )
    assert f["always_empty"] == [0.1, 0.2]


def test_planned_and_static_backtests_are_not_mixed_up() -> None:
    """The ten rows against the table of the report, which keeps the two kinds apart."""
    printed = pd.read_csv(REPO / "app" / "bundle" / "tables" / "table6_lambda.csv")
    shown = experiments.aversion_table(RESULTS)
    for r in printed.itertuples():
        kind = experiments.RECOURSE["with" if r.recourse else "without"]
        row = shown[(shown.series == kind) & (shown.lam == r.lam)].iloc[0]
        assert row.volatility == pytest.approx(r.volatility, abs=1e-12)
        assert row.cvar == pytest.approx(r.cvar95, abs=1e-12)
        assert np.isnan(row.sharpe) if r.empty_share == 1 else row.sharpe == pytest.approx(r.sharpe)
    drawn = experiments.risk_and_return(RESULTS)
    assert drawn.groupby("series").size().to_dict() == dict.fromkeys(experiments.RECOURSE.values(), 5)
    assert [n for n in drawn.name if "," in n] == ["λ = 0.1, 0.2"]


def test_the_number_of_stages_says_what_the_report_says() -> None:
    f = experiments.stages_facts(RESULTS)
    used, (best, worst) = f["used"], f["others_realized"]
    in_report(
        rf"The score chose H={f['H']} and \lambda_{{ms}}={f['lam_ms']:g}",
        "four settings never left cash, and the other 12 lost against it",
        f"it expected to gain {used['expected']:.1f} bp per week over cash, and it lost "
        f"{-used['realized']:.1f} bp "
        f"({-best:.0f} to {-worst:.0f} bp with the four other draws)",
        f"These costs explain {used['costs']:.1f} bp of the difference",
        "with each of four other draws of the trees, H=3 scored better than H=4",
        f"but in only {f['two_stages_cash'][8]:.0%} of the weeks with 8",
    )
    assert (f["never_left_cash"], f["lost_against_cash"], f["settings"]) == (4, 12, 16)
    assert f["other_draws_where_3_beats_4"] == f["other_draws"] == 4
    assert f["one_stage_cash"] == f["net_forecasts_cash"] == 1


def test_the_trees_say_what_the_report_says() -> None:
    f = experiments.tree_facts(RESULTS)
    in_report(
        f"``all cash'' on {f['cash_at_selected']} of the {f['built_at_selected']} trees",
        f"On {f['one_sleeve_dates']} of the {f['dates']} dates, all {f['trees']} trees put the money in the "
        "same single",
        f"on the other {f['cash_dates']}, all of them hold only cash",
        f"on {f['mixed_dates']} of the {f['dates']} dates, some of the {f['trees']} trees hold only cash "
        f"while others ask for a leverage of up to {f['largest']:.0f}",
    )
    rows = experiments.tree_rows(RESULTS)
    assert (rows.groupby(["row", "series"]).size() == 20).all()
    order = list(dict.fromkeys(rows.row))
    assert [r.split(", ")[1] for r in order] == ["calm"] * 6 + ["stress"] * 6 and order[:6] == sorted(
        order[:6]
    )


def test_the_algorithms_say_what_the_report_says() -> None:
    f = experiments.algorithm_facts(RESULTS)
    first, last = f["sddp_iterations"]
    low, high = f["ph_wrong_gap"]
    minutes, gaps, ef = f["large_ph_minutes"], f["large_ph_gap"], f["large_ef"]
    early = f["sddp_early_stop"]
    in_report(
        f"in {first} to {last} iterations and under 3 seconds",
        f"would have stopped after only {early[0]} to {early[1]} iterations",
        f"PH stops {low:.0f} to {high:.0f} bp from the optimum (status W)",
        "all 12 runs end within 0.006 bp of the optimum (10 converge, 2 reach 500 iterations)",
        f"the EF still solves in {ef[0]:.0f} to {ef[1]:.0f} seconds and SDDP in under 3 seconds, while PH "
        f"takes {minutes[0]:.0f} to {minutes[1]:.0f} minutes and stops {gaps[0]:.0f} to {gaps[1]:.0f} bp "
        "away",
        "PH never stops at a wrong point",
        "the six wrong stops remain",
    )
    assert RESULTS.table("exp_algorithms").query("method == 'SDDP'").time.max() < 3
    assert f["no_cvar_adaptive"][:2] == (12, 10) and 0.005 < f["no_cvar_adaptive"][2] <= 0.006
    assert f["no_cvar_wrong"] == 0 and f["ph_wrong"] == f["published_wrong"] == 6
    assert f["wrong_trees"] == ["2013-01-02", "2015-08-26"]


@pytest.mark.parametrize("check", list(experiments.CHECKS))
def test_a_run_that_disagrees_has_no_distance(check: str) -> None:
    runs = experiments.runs_of_algorithms(RESULTS, check)
    assert set(runs.state) <= set(experiments.STATES.values()) and runs.row.notna().all()
    assert runs.gap[runs.state == "paths still disagree"].isna().all()
    assert (runs.gap[runs.state == "at the optimum"].abs() < 0.01).all()
    assert not runs.duplicated(["row", "column"]).any()


def test_the_history_ends_where_the_run_ended() -> None:
    runs = experiments.runs_of_algorithms(RESULTS, "As in the report").set_index(["row", "column"])
    for tree in experiments.tree_names(RESULTS):
        path = experiments.hedging(RESULTS, tree, "distance").groupby("series")
        for rule, end in path.value.last().items():
            assert path.iteration.last()[rule] == runs.iterations[rule, tree]
            if np.isfinite(runs.gap[rule, tree]):
                assert end == pytest.approx(runs.gap[rule, tree], abs=1e-6)
        sddp = experiments.bounds(RESULTS, tree).set_index(["iteration", "series"]).value
        last = runs.iterations["SDDP", tree]
        assert sddp[last, "lower bound"] <= 1e-6 and sddp[last, "exact upper bound"] >= -1e-6
        assert sddp[last, "exact upper bound"] - sddp[last, "lower bound"] <= 0.0101


# ------------------------------------------------------------------------------ reliability
def test_the_reliability_page_has_the_numbers_of_the_report() -> None:
    every = reliability.pairs(RESULTS, "test").set_index("row")
    assert len(every) == 21
    one = every.loc["CC − B3"]
    in_report(
        f"+{one.value:.2f} against B3 ({one.p:.2f})", f"(smallest p-value {every.p_corrected.min():.2f})"
    )
    first = every.iloc[0]
    assert (every.index[0], f"{first.value:.2f}", f"{first.p:.3f}") == ("CC − SP-CVaR", "1.11", "0.009")
    assert not (every.p_corrected < 0.05).any()


def test_the_draws_have_the_ranges_of_the_report() -> None:
    r = reliability.draw_ranges(RESULTS).map(lambda v: f"{v:.2f}")
    in_report(
        f"the Sharpe ratio is {r.low['B2']} to {r.high['B2']} for B2, {r.low['SP']} to {r.high['SP']} for SP "
        f"and {r.low['CC']} to {r.high['CC']} for CC",
        f"it is {r.low['SP-CVaR']} to {r.high['SP-CVaR']} for SP-CVaR and {r.low['SP-MS']} to "
        f"{r.high['SP-MS']} for SP-MS",
    )
    data = reliability.draws(RESULTS)
    assert (data.groupby("method").size() == 5).all() and set(data.method) == set(METHODS) - {"B1", "B3"}
    used = data[data.kind == "draw used in the study"].set_index("method").value
    study = saved.final_runs(RESULTS, "validation").sharpe
    np.testing.assert_allclose(used, study.loc[used.index], atol=1e-9)


@BOTH
def test_pairs_are_written_as_better_minus_worse(period: str) -> None:
    runs = saved.final_runs(RESULTS, period)
    # the study's test of a difference divides by n, its Sharpe ratio by n - 1
    sharpe = runs.sharpe * np.sqrt(runs.weeks / (runs.weeks - 1))
    for r in reliability.pairs(RESULTS, period).itertuples():
        better, worse = r.row.split(" − ")
        assert r.value == pytest.approx(sharpe[better] - sharpe[worse], abs=1e-9) and r.value >= 0
        # a two-sided test at 5% and a 95% interval are the same statement
        assert (r.low > 0) == (r.p < 0.05) == (r.kind == reliability.AWAY)
    some = reliability.pairs(RESULTS, period, ["B1", "CC", "SP"])
    whole = reliability.pairs(RESULTS, period).set_index("row").p_corrected
    assert len(some) == 3
    np.testing.assert_allclose(some.p_corrected, whole.loc[some.row])  # still corrected for 21 pairs


def test_ranks_and_luck() -> None:
    first, second = (reliability.ranks(RESULTS, p) for p in PERIODS)
    assert sorted(first) == sorted(second) == list(range(1, 8))
    assert (first.idxmin(), second.idxmin()) == ("B3", "CC")
    f = reliability.luck(RESULTS)
    assert f["best"] < f["by_luck"] and f["trials"] <= f["logged"]


# ------------------------------------------------------------------------------ the books
@BOTH
def test_the_gains_of_a_book_add_up(period: str) -> None:
    years = saved.final_runs(RESULTS, period).weeks / 52
    total = books.gains(RESULTS, period, METHODS, "asset").set_index(["part", "method"]).value[books.TOTAL]
    for m in METHODS:
        by_year = books.gains_by_year(RESULTS, period, m, "asset")
        whole = by_year[by_year.part == books.TOTAL].value.sum()
        assert whole == pytest.approx(total[m] * years[m], abs=1e-9), m
        assert books.instruments(RESULTS, period, m).value.sum() == pytest.approx(whole, abs=1e-9), m
        assert "2019" not in set(by_year.year) or period == "validation"


def test_the_split_by_trading_rule_adds_up_in_validation() -> None:
    years = saved.final_runs(RESULTS, "validation").weeks / 52
    per_year = books.gains(RESULTS, "validation", METHODS, "sleeve").set_index(["method", "part"]).value
    for m in METHODS:
        split = books.gains_by_year(RESULTS, "validation", m, "sleeve").groupby("part").value.sum()
        for part in (*books.SLEEVES, books.REST, books.TOTAL):
            assert split[part] == pytest.approx(per_year[m, part] * years[m], abs=1e-9), (m, part)
    assert books.gains_by_year(RESULTS, "test", "SP", "sleeve").empty


@BOTH
def test_the_exposures_and_the_map_are_the_saved_books(period: str) -> None:
    book = RESULTS.arrays("books")[f"SP_{period}_book"] / 100
    parts = books.exposure(RESULTS, period, "SP")
    rounding = 0.005 * (30 + 10)  # 30 positions and ten sums, each to the nearest 1% of the NAV
    np.testing.assert_allclose(parts.groupby("date").value.sum(), book.sum(axis=1), atol=rounding)
    gross = parts.value.abs().groupby(parts.date).sum()
    assert (gross >= np.abs(book).sum(axis=1) - rounding).all()  # a mean hides a change of sign
    whole = books.largest_exposure(RESULTS, period)["SP"]
    weeks = np.diff([*range(0, 4 * len(book), 4), len(saved.weekly(RESULTS, period, ["SP"]))])
    assert np.average(gross, weights=weeks) == pytest.approx(whole, abs=0.01)
    blocks = books.book_blocks(RESULTS, period, "SP")
    first = blocks[blocks.date == blocks.date.min()].set_index("ticker").value
    np.testing.assert_array_equal(first.loc[books.tickers(RESULTS)], book[0])
    assert (blocks.end > blocks.date).all()


def test_the_size_of_the_largest_books_is_the_one_of_the_report() -> None:
    size = books.largest_exposure(RESULTS, "validation")
    in_report(f"positions of about {size['SP']:.1f} times the NAV")
    assert size["B2"] == pytest.approx(size["SP"], abs=0.2)


@BOTH
def test_the_advice_of_the_trees(period: str) -> None:
    advice = books.advice(RESULTS, period).pivot(index="date", columns="series", values="value")
    assert (advice["cap advised by the tree"] <= saved.LEVERAGE_LIMIT + 1e-9).all()
    allocation = books.allocation(RESULTS, period)
    assert tuple(dict.fromkeys(allocation.series)) == books.SLEEVES
    cash = books.weeks_all_in_cash(RESULTS, period)
    assert cash == 0 if period == "validation" else cash == pytest.approx(163 / 356)
