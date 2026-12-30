"""What the pages of the study share: a text with its numbers and references, a formula with its
reading, a row of moments, the links to the code.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import streamlit as st

from ... import wiring
from ...charts.palette import Palette, palette
from ...content import CODE_URL
from ...content.cards.card import Code, Reading
from ...content.formulas import Formula, aligned
from ...content.language import known, t
from ...ports import Results
from ...services import cards, decisions
from ...services.references import References
from ...services.words import displayed, fill
from .. import show


@dataclass(frozen=True)
class Page:
    """A page of the study: its results, the numbers that its texts name, the references."""

    results: Results
    numbers: Mapping[str, str]
    references: References
    p: Palette

    def written(self, text: str) -> str:
        return displayed(self.references.cite(fill(t(text), self.numbers)))

    def say(self, text: str) -> None:
        st.markdown(self.written(text))


def page(title: str, question: str, more: Mapping[str, str] | None = None) -> Page:
    """The head of a page: its title and the question that it answers.

    A text can name a parameter («phi»), a frozen setting («lam») or a number of a method («CC.ret_t»).
    """
    results = wiring.results()
    numbers = cards.everything(results) | dict(more or {})
    new = Page(results, numbers, References(results), palette(show.dark()))
    st.title(t(title))
    st.markdown(new.written(question))
    return new


def week(results: Results, label: str = "Week of the real decision", first: str = "2015-08-26") -> str:
    """One of the 24 stored weeks. An option reads as in the address: date and market state."""
    stored = decisions.dates(results)
    options = [f"{d} {k}" for d, k in zip(stored.date, stored.kind, strict=True)]
    start = list(stored.date).index(first)
    chosen = st.selectbox(t(label), options, index=start, format_func=known, **show.linked("week"), width=240)
    return chosen.split()[0]


def formula(f: Formula | Sequence[str]) -> None:
    st.latex(f.tex if isinstance(f, Formula) else aligned(tuple(f)))


def readings(rows: Sequence[Reading], stacked: bool = False) -> None:
    """Each piece of a formula beside what it says; one under the other on a phone, or when ``stacked``."""
    for r in rows:
        if not r.tex or stacked:
            if r.tex:
                st.latex(r.tex)
            st.markdown(t(r.says))
            continue
        left, right = st.columns([5, 6], gap="medium", vertical_alignment="center")
        left.latex(r.tex)
        right.markdown(t(r.says))


def moments(rows: Sequence[tuple[str, str]], stacked: bool = False) -> None:
    """Boxes in the order of time: (when, what happens). They stand under each other on a phone."""
    if stacked:
        st.markdown("\n".join(t("- **{title}.** {text}", title=a, text=b) for a, b in rows))
        return
    for cell, (when, what) in zip(st.columns(len(rows)), rows, strict=True):
        with cell.container(border=True, height="stretch"):
            st.markdown(f"**{t(when)}**")
            st.markdown(t(what))


def table(head: Sequence[str], rows: Sequence[Sequence[str]]) -> None:
    """A small table of words, with three narrow columns at most: a phone cuts what is wider. Bars
    inside mathematics must be written \\lvert, \\rvert."""
    show.words(head, rows)


def boxes(rows: Sequence[Sequence[str]], widths: Sequence[int]) -> None:
    """A table of longer texts: one box per row. The cells stand under each other on a phone, where a
    table with four columns would be cut."""
    for row in rows:
        with st.container(border=True):
            for cell, text in zip(st.columns(widths, gap="medium"), row, strict=True):
                cell.markdown(known(text))


def code(rows: Sequence[Code]) -> None:
    """The last block of every page: where the study does what the page explains."""
    st.subheader(t("Where in the code"))
    code_list(rows)


def code_list(rows: Sequence[Code]) -> None:
    lines = [
        t(
            "- {what}: {place}",
            what=r.what,
            place=t("{link} in `{path}`", link=f"[`{r.name}`]({CODE_URL}/{r.path})", path=r.path),
        )
        for r in rows
    ]
    st.markdown("\n".join(lines))


def reads(text: str) -> None:
    """How to read what stands above."""
    st.markdown(t("**How to read it.** {text}", text=t(text)))
