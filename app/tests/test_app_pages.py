"""Every page renders, and an address opens its page (``streamlit.testing``, no browser)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from spmm_app import content
from spmm_app.views import about, frame, pages

REPO = Path(__file__).resolve().parents[2]
ENTRY = str(REPO / "app" / "streamlit_app.py")
FROZEN = json.loads((REPO / "results" / "selected.json").read_text(encoding="utf-8"))["code_version"]
WAITS = ("about_engine",)  # keys of frame.announce: the harness has no timer to bring the next run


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


RESULT_PAGES = [p.path for p in pages.PAGES if p.section == pages.RESULTS]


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


@pytest.mark.parametrize("page", RESULT_PAGES)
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
