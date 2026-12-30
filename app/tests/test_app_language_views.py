"""The tour of the app in Chinese: every page with every view that a visitor can open."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator

import pytest
import tour
from streamlit.testing.v1 import AppTest
from test_app_language import STAYS, unclosed

from spmm_app.content import language
from spmm_app.content.language import ENGLISH, ZH


def words_of(at: AppTest) -> Iterator[tuple[str, str]]:
    """What a visitor can read on a page, charts and tables included."""

    def walk(node, key: str = "") -> Iterator[tuple[str, str]]:
        if isinstance(node, dict):
            for k, v in node.items():
                if k not in ("id", "formId", "url", "urlPathname", "data", "arrowData", "fileName"):
                    yield from walk(v, k)
        elif isinstance(node, list):
            for v in node:
                yield from walk(v, key)
        elif isinstance(node, str):
            if key in ("spec", "columns") and node.startswith("{"):
                yield from walk(json.loads(node), key)
            else:
                yield key, node

    for kind, content in tour.protos(at):
        for _, text in walk(content):
            yield kind, text


SENTENCE = re.compile(r"(?:\b[A-Za-z][a-z’'-]+\b[ ,;:]+){4,}")


def left_in_english(text: str) -> list[str]:
    bare = re.sub(STAYS + r"|\]\([^)]*\)|https?://\S+", " · ", text, flags=re.DOTALL)
    return SENTENCE.findall(bare)


def marked(stop: tour.Stop):
    needs = [pytest.mark.data] if stop.name.startswith(tour.NEEDS_HISTORY) else []
    return pytest.param(stop, id=stop.name, marks=needs)


@pytest.mark.parametrize("stop", [marked(s) for s in tour.stops()])
def test_every_view_is_in_chinese(stop: tour.Stop, monkeypatch: pytest.MonkeyPatch) -> None:
    tour.without_waits(monkeypatch.setattr)
    language.untranslated.clear()
    at = tour.visit(stop, ZH)
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]
    assert {t for t in language.untranslated if ENGLISH.search(re.sub(STAYS, "", t))} <= {"Sharpe"}
    for kind, text in words_of(at):
        if stop.page == "about" and "doi.org" in text:
            continue  # the references of the report
        assert not left_in_english(text), (kind, text[:300])
        bare = re.sub(STAYS, "x", text, flags=re.DOTALL)
        assert not re.search(r"[\u4e00-\u9fff，。；：] [\u4e00-\u9fff，。；：]", bare), (kind, text[:300])
        assert unclosed(text) == [], (kind, text[:300])


def test_an_english_sentence_on_a_page_is_caught() -> None:
    assert left_in_english("The fund starts in cash and decides every week.")
    assert not left_in_english("SP-CVaR 的 mean-matched 样本，见 `src/spmm/run.py`，$x$ progressive hedging")
