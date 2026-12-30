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


def open_app(page: str | None = None, announced: bool = True, **query: str) -> AppTest:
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
    at = open_app("about", period="test", methods="SP,B3")
    assert titles(at) == ["About"]
    assert dict(at.query_params) == {"period": "test", "methods": "SP,B3"}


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


def test_about_announces_the_slow_check_before_it_runs() -> None:
    """First run: the message and the stamp, and nothing of the check yet."""
    at = open_app("about", announced=False)
    assert not at.exception
    assert [i.value for i in at.info] == [about.WAITING]
    assert not at.success and not at.code
    assert f"code version {FROZEN}" in footer(at)
