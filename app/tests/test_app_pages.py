"""Every page renders, and an address opens its page (``streamlit.testing``, no browser)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from spmm_app import content, wiring
from spmm_app.content.cards import PARTS, TITLES
from spmm_app.content.methods import METHODS, full_name
from spmm_app.services import decisions, experiments
from spmm_app.views import about, frame, pages
from spmm_app.views.results import stochastic

REPO = Path(__file__).resolve().parents[2]
ENTRY = str(REPO / "app" / "streamlit_app.py")
FROZEN = json.loads((REPO / "results" / "selected.json").read_text(encoding="utf-8"))["code_version"]
WAITS = (
    "about_engine",
    "about_replay",
    "backtest_history",
)  # keys of frame.announce: the harness has no timer to bring the next run


def open_app(page: str | None = None, announced: bool = True, **query: str | list[str]) -> AppTest:
    at = AppTest.from_file(ENTRY, default_timeout=120)
    if page is not None:
        at.query_params["page"] = page
    for key, value in query.items():
        at.query_params[key] = value
    if announced:
        for key in WAITS:
            at.session_state[key] = frame.SHOWN
    return at.run()


def titles(at: AppTest) -> list[str]:
    return [t.value for t in at.title]


def footer(at: AppTest) -> str:
    return at.caption[-1].value


def test_the_page_list_is_sound() -> None:
    paths = [p.path for p in pages.PAGES]
    assert len(set(paths)) == len(paths)
    assert all(p == p.lower() and "/" not in p and p for p in paths)
    assert [p.default for p in pages.PAGES].count(True) == 1
    assert {p.section for p in pages.PAGES} <= set(pages.SECTIONS)


@pytest.mark.parametrize("page", [p.path for p in pages.PAGES])
def test_every_page_renders_with_its_stamp(page: str) -> None:
    at = open_app(page)
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]
    assert content.NOTICE in footer(at)
    assert f"code version {FROZEN}" in footer(at)
    assert content.REPOSITORY_URL in footer(at)


def test_the_first_page_is_the_overview() -> None:
    at = open_app()
    assert titles(at) == [content.STUDY_TITLE]
    assert dict(at.query_params) == {}


def test_an_address_opens_its_page_and_keeps_the_rest_of_the_query() -> None:
    at = open_app("about", period="Test", methods=["SP", "B3"])
    assert titles(at) == ["About"]
    assert dict(at.query_params) == {"period": "Test", "methods": ["SP", "B3"]}


@pytest.mark.parametrize("name", ["About", "about/", "/about"])
def test_a_page_name_is_read_loosely(name: str) -> None:
    assert titles(open_app(name)) == ["About"]


def test_an_unknown_page_name_opens_the_first_page() -> None:
    at = open_app("no-such-page")
    assert not at.exception
    assert titles(at) == [content.STUDY_TITLE]
    assert "page" not in at.query_params


def test_about_shows_where_the_code_runs_and_that_it_is_the_frozen_code() -> None:
    at = open_app("about")
    assert [s.value for s in at.success] == [
        "The frozen research code is loaded here, and both solvers return the known answers."
    ]
    facts = json.loads(at.code[0].value)
    assert facts["runtime"]["kind"] == "local"
    assert facts["engine"]["code_version"] == facts["frozen"]["code_version"] == FROZEN
    assert facts["engine"]["can_solve"] is True
    assert facts["bundle"]["faults"] == [] and facts["bundle"]["manifest"] in footer(at)
    assert [c["ok"] for c in facts["engine"]["checks"]] == [True, True]
    assert content.REPORT_COMMIT in at.markdown[0].value


def test_about_solves_seven_saved_decisions_again() -> None:
    at = open_app("about")
    assert json.loads(at.code[0].value)["engine"]["replay"] == []
    at.button[0].click().run()
    assert not at.exception and not at.error
    assert "the commit covers the app itself" in " ".join(c.value for c in at.caption)
    assert at.success[-1].value == "The seven books found here are the books that the study saved."
    found = json.loads(at.code[0].value)["engine"]["replay"]
    assert tuple(r["method"] for r in found) == METHODS
    assert all(r["same"] and r["held"] >= 3 for r in found), found


def test_a_check_that_fails_can_be_asked_again(monkeypatch) -> None:
    """The fault is told once, in words. The page is not lost, and the button works again."""
    from spmm_app.ports import PortError

    working, calls = about.replay, []

    def first_fails(port):
        calls.append(1)
        if len(calls) == 1:
            raise PortError("the solver found no answer")
        return working(port)

    monkeypatch.setattr(about, "replay", first_fails)
    at = open_app("about")
    at.button[0].click().run()
    assert not at.exception
    assert at.error[0].value == "The decisions cannot be solved again: the solver found no answer."
    assert at.code  # the rest of the page is there
    next(b for b in at.button if b.label == "Try again").click().run()
    while at.info:  # the message before the second try
        at.session_state["about_replay"] = "shown"
        at.run()
    assert not at.exception and not at.error and len(calls) == 2
    assert at.success[-1].value.startswith("The seven books found here")


def test_what_is_weak_in_the_data_is_told_beside_the_results() -> None:
    def text(page: str) -> str:
        at = open_app(page)
        return " ".join(e.value for e in [*at.markdown, *at.caption])

    data, board, limits, practice = (text(p) for p in ("data", "scoreboard", "limits", "practice"))
    for page in (data, board):
        assert "chosen in 2026" in page and "December 2013 and September 2015" in page
        assert "2.2% to 2.5%" in page
    assert "written from memory" in data and "28 December 2023" in data
    assert "30 September 2015, had a VIX of 24.5" in data
    assert "the bill rate on all its cash" in limits and "at one closing price" in limits
    assert "near 0.9 before such data tell it from zero in four cases out of five" in board
    assert "a true ratio must be near 0.9 to be told from zero" in " ".join(practice.split())
    # both periods, and the promise of CC beside what happened
    assert "at most 13.4% of the weeks in validation and 6.5% in the test" in " ".join(practice.split())
    assert "42% to 49% and 36% to 48%" in " ".join(practice.split())
    assert "in 3.0% of the weeks in validation and in 1.4% of those of the test" in practice


EXPERIMENT_PAGES = ["stochastic", "algorithms"]  # validation only: no choice of period or methods
RESULT_PAGES = [p.path for p in pages.PAGES if p.section == pages.RESULTS and p.path not in EXPERIMENT_PAGES]


def charts(at: AppTest) -> list:
    return [e for e in at if e.type == "vega_lite_chart"]


@pytest.mark.parametrize("period", ["Validation", "Test"])
@pytest.mark.parametrize("page", RESULT_PAGES)
def test_a_results_page_shows_the_period_of_its_address(page: str, period: str) -> None:
    at = open_app(page, period=period)
    assert not at.exception and not at.error
    assert at.caption[0].value.startswith(f"**{period}**")
    assert ("in-sample" in at.caption[0].value) == (period == "Validation")
    assert len(charts(at)) >= 2
    assert len(at.dataframe) >= len(charts(at)) and len(at.download_button) == len(at.dataframe)
    head = at.download_button[0].proto  # every download names the code and the results it comes from
    assert head.label == "Download as CSV"


# ------------------------------------------------------------------------------ the pages of the study
STUDY_PAGES = [p.path for p in pages.PAGES if p.section == pages.STUDY]
TEACHING = [p for p in STUDY_PAGES if p not in ("overview", "about")]


def text_of(at: AppTest) -> str:
    return "\n".join(e.value for e in [*at.markdown, *at.caption, *at.latex])


@pytest.mark.parametrize("page", TEACHING)
def test_a_page_of_the_study_asks_a_question_and_ends_with_the_code(page: str) -> None:
    at = open_app(page)
    assert "?" in at.markdown[0].value, "the question that the page answers"
    if page != "methods":  # there, each card ends with its own code
        assert at.subheader[-1].value == "Where in the code"
    assert content.CODE_URL in text_of(at)
    assert not re.search(r"[«»]|\bnan\b|(?<![\w`])@[A-Z]\w+\d{4}", text_of(at))
    assert len(at.dataframe) >= len(charts(at))  # a table under every figure


def test_a_method_opens_with_its_twelve_parts() -> None:
    heads = [f"{i}. {TITLES[p]}" for i, p in enumerate(PARTS, 1)]
    for method in METHODS:
        at = open_app("methods", method=method)
        assert not at.exception and full_name(method) in [h.value for h in at.header]
        assert [s.value for s in at.subheader] == heads, method
        assert len(charts(at)) == 4, method


def test_two_methods_stand_side_by_side() -> None:
    at = open_app("methods", method="CC", **{"with": "B3"})
    assert not at.exception and {full_name("CC"), full_name("B3")} <= {h.value for h in at.header}
    assert len(charts(at)) == 8
    at = open_app("methods", method="CC", **{"with": "CC"})  # a method is not compared with itself
    assert not at.exception and len(charts(at)) == 4


def test_the_week_of_a_decision_is_in_the_address() -> None:
    known = decisions.dates(wiring.results())
    for date, kind in ((known.date.iloc[0], known.kind.iloc[0]), (known.date.iloc[-1], known.kind.iloc[-1])):
        for page in ("methods", "signals", "limits", "measures"):
            at = open_app(page, week=f"{date} {kind}")
            assert not at.exception and next(s for s in at.selectbox if s.key == "week").value[:10] == date
    at = open_app("methods", week="2020-03-18 stress")  # the test years are not in the store
    assert not at.exception and next(s for s in at.selectbox if s.key == "week").value[:10] == "2015-08-26"


def test_the_controls_of_the_teaching_figures() -> None:
    at = open_app("measures", book_of="SP-MS", week="2013-01-02 calm")
    empty = "SP-MS holds nothing in that week: every scenario gives the same result."
    assert not at.exception and [i.value for i in at.info] == [empty] and len(charts(at)) == 1
    at = open_app("measures", book_of="SP-CVaR", week="2015-08-26 stress")
    assert not at.info and len(charts(at)) == 2
    at.select_slider[0].set_value(80).run()
    assert not at.exception
    at = open_app("limits", instrument="GLD")
    for size in (10, 5000):
        at.select_slider[0].set_value(size).run()
        assert not at.exception and len(charts(at)) == 1
    at = open_app("scenarios", vix="45")
    assert at.slider[0].value == 45 and not at.exception
    at = open_app("signals", instrument="TLT")  # not in the universe
    assert not at.exception and "ES=F will earn" in text_of(at)


def test_the_controls_filter_the_methods() -> None:
    at = open_app("scoreboard", period="Test", methods=["B3", "CC"])
    assert list(at.dataframe[0].value.method) == ["B3", "CC"]
    at.pills[0].set_value(["CC"]).run()
    assert list(at.dataframe[0].value.method) == ["CC"]


def test_an_unknown_value_in_an_address_gives_the_default() -> None:
    at = open_app("scoreboard", period="tomorrow", methods=["XX"])
    assert not at.exception and at.caption[0].value.startswith("**Validation**")
    assert len(at.dataframe[0].value) == 7


@pytest.mark.parametrize("page", RESULT_PAGES)
def test_no_method_gives_a_message_and_no_chart(page: str) -> None:
    at = open_app(page)
    at.pills[0].set_value([]).run()
    assert not at.exception and [i.value for i in at.info] == ["Choose at least one method."]
    assert not charts(at)
    assert f"code version {FROZEN}" in footer(at)


@pytest.mark.parametrize("page", RESULT_PAGES)
@pytest.mark.parametrize("method", ["B1", "SP-CVaR"])
def test_a_page_works_with_a_single_method(page: str, method: str) -> None:
    for period in ("Validation", "Test"):  # SP-CVaR never starts a test week above a limit
        at = open_app(page, period=period, methods=[method])
        assert not at.exception and not at.error, (page, method, period)


def test_the_text_on_sharpe_ratios_follows_the_data() -> None:
    text = " ".join(m.value for m in open_app("scoreboard").markdown)
    assert "about 0.38" in text
    assert "None of the 14 intervals lies above zero" in text
    assert "One lies below zero: SP-CVaR in the test period (−1.47 to −0.02)" in text


@pytest.mark.parametrize("name", list(stochastic.EXPERIMENTS))
def test_an_experiment_shows_its_question_its_answer_and_its_charts(name: str) -> None:
    at = open_app("stochastic", experiment=name)
    assert not at.exception and not at.error, [e.value for e in at.exception]
    assert at.caption[0].value.startswith("**Validation years only**")
    assert at.subheader[0].value.endswith("?")
    answers = [m.value for m in at.markdown if m.value.startswith("**What the report concludes.**")]
    assert len(answers) == 1 and "nan" not in answers[0]
    assert len(charts(at)) >= 1 and len(at.dataframe) >= len(charts(at))


def test_every_comparison_and_every_tree_of_the_algorithms() -> None:
    trees = experiments.tree_names(wiring.results())
    assert trees[0] == "2013-01-02" and len(trees) == 4
    for tree in trees:
        at = open_app("algorithms", tree=tree)
        assert not at.exception and len(charts(at)) == 5
    for check in experiments.CHECKS:
        at = open_app("algorithms", check=check)
        assert not at.exception and len(charts(at)) == 5
        rows = set(at.dataframe[0].value.algorithm)
        assert len(rows) == (3 if check == "Adaptive rule as published" else 8), check


@pytest.mark.parametrize("period", ["Validation", "Test"])
@pytest.mark.parametrize("method", METHODS)
def test_the_book_of_every_method(method: str, period: str) -> None:
    at = open_app("books", period=period, method=method)
    assert not at.exception and f"The book of {method}" in [s.value for s in at.subheader]
    assert len(charts(at)) == (9 if period == "Validation" else 8)


def test_the_text_on_pairs_and_draws_follows_the_data() -> None:
    text = " ".join(m.value for m in open_app("reliability", period="Test").markdown)
    assert "3 of the 21 differences have a p-value below 0.05; the smallest is 0.009 (CC − SP-CVaR)" in text
    assert "the smallest p-value is 0.18, and no difference is significant" in text
    assert "−1.02 to −0.37 for SP-CVaR" in text and "−0.78 to −0.04 for SP-MS" in text


@pytest.mark.parametrize("page", RESULT_PAGES + EXPERIMENT_PAGES)
def test_a_damaged_result_file_gives_a_named_error_and_no_number(page: str, monkeypatch) -> None:
    from spmm_app.bundle import BundleAdapter
    from spmm_app.ports import PortError

    def broken(self, name: str):
        raise PortError(f"{name}.parquet is not the file of the manifest")

    monkeypatch.setattr(BundleAdapter, "table", broken)
    at = open_app(page)
    assert not at.exception
    assert len(at.error) == 1 and "is not the file of the manifest" in at.error[0].value
    assert not charts(at) and not at.dataframe


def test_about_announces_the_slow_check_before_it_runs() -> None:
    """First run: the message and the stamp, and nothing of the check yet."""
    at = open_app("about", announced=False)
    assert not at.exception
    assert [i.value for i in at.info] == [about.WAITING]
    assert not at.success and not at.code
    assert f"code version {FROZEN}" in footer(at)
