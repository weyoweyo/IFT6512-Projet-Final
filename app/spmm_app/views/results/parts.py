"""What the results pages share: the row of controls, and the words around the figures.

The controls write their value in the address and keep it from page to page, so a view can be
sent as a link.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from ... import wiring
from ...charts.palette import Palette, palette
from ...content.language import day, t
from ...content.methods import METHODS
from ...ports import Results
from ...services import results as saved
from ...services.words import minus
from .. import show
from ..show import dark, figure, linked, table

PERIODS = {
    "Validation": "validation",
    "Test": "test",
}  # name in the menu and in the address -> name in the data
# One method per family, chosen for the reading of the charts and not for its result.
HIGHLIGHTED = ("B1", "CC", "SP", "SP-MS")
ENDS = ("first_execution", "last_day")
__all__ = [  # some come from the module that every section shares
    "linked",
    "Choice",
    "answer",
    "controls",
    "dark",
    "figure",
    "minus",
    "one_method",
    "table",
    "validation_only",
]


@dataclass(frozen=True)
class Choice:
    results: Results
    period: str
    methods: tuple[str, ...]  # always in the fixed order
    highlight: tuple[str, ...]  # empty: every method keeps its colour
    window: tuple[pd.Timestamp, pd.Timestamp] | None  # zoom of the time charts only
    p: Palette

    @property
    def facts(self) -> dict:
        return saved.period_facts(self.results, self.period)


def controls(*, time_axis: bool = True, highlight: bool = True) -> Choice:
    """The row of controls and the line that says what the period is. Stops if no method is chosen."""
    results = wiring.results()
    row = st.container(horizontal=True, gap="medium")  # wraps on a narrow screen
    with row:
        name = st.segmented_control(
            t("Period"),
            list(PERIODS),
            default="Validation",
            format_func=t,
            required=True,
            **linked("period"),
        )
    period = PERIODS[name]
    facts = saved.period_facts(results, period)
    with row:
        chosen = st.pills(
            t("Methods"),
            METHODS,
            selection_mode="multi",
            default=METHODS,
            **linked("methods"),
            wrap=True,
        )
    marked: list[str] = []
    if highlight:
        with row:
            marked = st.multiselect(
                t("Highlight (up to four)"),
                METHODS,
                default=HIGHLIGHTED,
                max_selections=4,
                **linked("highlight"),
                help=t(
                    "The other methods are drawn in grey. Leave it empty to give every method its colour."
                ),
                width=360,
            )
    window = None
    if time_axis:
        first, last = (pd.Timestamp(facts[k]).year for k in ENDS)
        with row:
            low, high = st.slider(
                t("Years shown"),
                first,
                last,
                (first, last),
                **linked(f"{period}_years"),
                help=t("Zooms the time charts. The measures always cover the whole period."),
                width=200,
            )
        if (low, high) != (first, last):
            window = (pd.Timestamp(low, 1, 1), pd.Timestamp(high, 12, 31))
    st.caption(_period_line(period, facts))
    if not chosen:
        st.info(t("Choose at least one method."))
        st.stop()
    methods = tuple(m for m in METHODS if m in chosen)
    front = tuple(m for m in methods if m in marked)
    return Choice(results, period, methods, front, window, palette(dark()))


def _period_line(period: str, facts: dict) -> str:
    first, last = (pd.Timestamp(facts[k]) for k in ENDS)
    span = t(
        "{first} to {last}, {weeks} complete weeks",
        first=day(first),
        last=day(last),
        weeks=facts["complete_weeks"],
    )
    if period == "validation":
        return t(
            "**Validation**, {span}. The settings of the methods were chosen on these years: in-sample.",
            span=span,
        )
    return t(
        "**Test**, {span}. Every setting was frozen before these years were used, and none was "
        "changed afterwards.",
        span=span,
    )


def validation_only(results: Results) -> Palette:
    """For the pages without a choice of period: says which years they use; returns the colours."""
    first, last = (pd.Timestamp(saved.period_facts(results, "validation")[k]).year for k in ENDS)
    st.caption(
        t(
            "**Validation years only** ({first}–{last}): these experiments never use the test period.",
            first=first,
            last=last,
        )
    )
    return palette(dark())


def answer(text: str) -> None:
    """What the report concludes, set apart from the evidence below it."""
    with st.container(border=True):
        st.markdown(t("**What the report concludes.** {text}", text=text))


def one_method(key: str, options: tuple[str, ...] = METHODS, default: str = "SP") -> str:
    """The method of a view that shows a single one."""
    code = st.segmented_control(t("Method"), options, default=default, required=True, **linked(key))
    show.name(code)
    return code
