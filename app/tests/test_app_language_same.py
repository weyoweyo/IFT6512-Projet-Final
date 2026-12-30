"""What must be the same in both languages: the numbers of a page, its files, the titles of its charts."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator

import altair as alt
import pytest
import streamlit as st
import tour

from spmm_app.content.language import EN, ZH
from spmm_app.views import pages, show


@pytest.mark.parametrize("page", [p.path for p in pages.PAGES])
def test_both_languages_show_the_same_numbers(page: str) -> None:
    """The numbers of the texts, page by page, whatever their order in the sentence."""
    monkeyed = {}
    for lang in (EN, ZH):
        at = tour.visit(tour.Stop(page, page), lang)
        said = [m.value for m in (*at.markdown, *at.caption, *at.metric)]
        monkeyed[lang] = Counter(n for text in said for n in re.findall(r"−?\d[\d,]*\.\d+%?", text))
    assert monkeyed[EN] == monkeyed[ZH]


def titled(node, path: tuple = ()) -> Iterator[tuple]:
    """Where a chart has a title of its own, the lines of its tooltips left out."""
    if isinstance(node, dict):
        if "title" in node:
            yield path
        for key, inner in node.items():
            if key not in ("tooltip", "datasets"):
                yield from titled(inner, (*path, key))
    elif isinstance(node, list):
        for i, inner in enumerate(node):
            yield from titled(inner, (*path, i))


def test_a_chart_gets_no_title_that_it_did_not_have(monkeypatch: pytest.MonkeyPatch) -> None:
    """Vega-Lite writes the titles that two layers give to one axis side by side, but leaves out the name
    of a column if another layer has a title. A translated name of a column would come on top of it."""
    tour.without_waits(monkeypatch.setattr)
    drawn, translated = [], show.translated

    def keep(chart, word) -> dict:
        drawn.append((chart, translated(chart, word)))
        return drawn[-1][1]

    monkeypatch.setattr(show, "translated", keep)
    for page in pages.PAGES:
        tour.visit(tour.Stop(page.path, page.path), ZH)
    assert len(drawn) > 40
    for chart, spec in drawn:
        with alt.data_transformers.enable("default", max_rows=None):
            assert set(titled(spec)) == set(titled(chart.to_dict()))


WITH_FILES = [s for s in tour.stops() if s.name in {p.path for p in pages.PAGES} or s.page == "decision"]


@pytest.mark.parametrize("stop", WITH_FILES, ids=lambda s: s.name)
def test_a_file_is_the_same_in_both_languages(stop: tour.Stop, monkeypatch: pytest.MonkeyPatch) -> None:
    """A download is read by programs, and its columns are the names of the code and of the report."""
    tour.without_waits(monkeypatch.setattr)
    draw, files = st.download_button, {EN: {}, ZH: {}}
    for lang, kept in files.items():

        def keep(label: str, data: str, *, kept=kept, **how: object) -> bool:
            timed = how["key"] == "lab_summary_csv"  # its last column is the measured time of a solve
            kept[how["file_name"]] = re.sub(r",[^,\n]*$", "", data, flags=re.M) if timed else data
            return draw(label, data, **how)

        monkeypatch.setattr(st, "download_button", keep)
        tour.visit(stop, lang)
    assert files[ZH] == files[EN]
