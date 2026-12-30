"""What the results pages share: the row of controls, and how a figure is shown.

The controls write their value in the address and keep it from page to page, so a view can be
sent as a link. A figure always comes with one line that says how to read it, and with its numbers.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from ... import wiring
from ...charts.figures import Figure
from ...charts.palette import Palette, palette
from ...content.methods import METHODS, full_name
from ...ports import Results
from ...services import diagnostics
from ...services import results as saved

PERIODS = {
    "Validation": "validation",
    "Test": "test",
}  # name in the menu and in the address -> name in the data
# One method per family, chosen for the reading of the charts and not for its result.
HIGHLIGHTED = ("B1", "CC", "SP", "SP-MS")
BIND = "query-params"
ENDS = ("first_execution", "last_day")
LONG = 40  # rows: a longer table scrolls inside its frame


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
            "Period", list(PERIODS), default="Validation", required=True, key="period", bind=BIND
        )
    period = PERIODS[name]
    facts = saved.period_facts(results, period)
    with row:
        chosen = st.pills(
            "Methods", METHODS, selection_mode="multi", default=METHODS, key="methods", bind=BIND, wrap=True
        )
    marked: list[str] = []
    if highlight:
        with row:
            marked = st.multiselect(
                "Highlight (up to four)",
                METHODS,
                default=HIGHLIGHTED,
                max_selections=4,
                key="highlight",
                bind=BIND,
                help="The other methods are drawn in grey. Leave it empty to give every method its colour.",
                width=360,
            )
    window = None
    if time_axis:
        first, last = (pd.Timestamp(facts[k]).year for k in ENDS)
        with row:
            low, high = st.slider(
                "Years shown",
                first,
                last,
                (first, last),
                key=f"{period}_years",
                bind=BIND,
                help="Zooms the time charts. The measures always cover the whole period.",
                width=200,
            )
        if (low, high) != (first, last):
            window = (pd.Timestamp(low, 1, 1), pd.Timestamp(high, 12, 31))
    st.caption(_period_line(period, facts))
    if not chosen:
        st.info("Choose at least one method.")
        st.stop()
    methods = tuple(m for m in METHODS if m in chosen)
    front = tuple(m for m in methods if m in marked)
    return Choice(results, period, methods, front, window, palette(dark()))


def dark() -> bool:
    return st.context.theme.type == "dark"


def _period_line(period: str, facts: dict) -> str:
    first, last = (pd.Timestamp(facts[k]) for k in ENDS)
    span = f"{first.day} {first:%B %Y} to {last.day} {last:%B %Y}, {facts['complete_weeks']} complete weeks"
    if period == "validation":
        return f"**Validation**, {span}. The settings of the methods were chosen on these years: in-sample."
    return (
        f"**Test**, {span}. Every setting was frozen before these years were used, and none was changed "
        "afterwards."
    )


def validation_only(results: Results) -> Palette:
    """For the pages without a choice of period: says which years they use; returns the colours."""
    first, last = (pd.Timestamp(saved.period_facts(results, "validation")[k]).year for k in ENDS)
    st.caption(f"**Validation years only** ({first}–{last}): these experiments never use the test period.")
    return palette(dark())


def answer(text: str) -> None:
    """What the report concludes, set apart from the evidence below it."""
    with st.container(border=True):
        st.markdown(f"**What the report concludes.** {text}")


def one_method(key: str, options: tuple[str, ...] = METHODS, default: str = "SP") -> str:
    """The method of a view that shows a single one."""
    code = st.segmented_control("Method", options, default=default, required=True, key=key, bind=BIND)
    st.caption(full_name(code) + ".")
    return code


def minus(text: str) -> str:
    """Hyphens in front of a digit become real minus signs."""
    return re.sub(r"(?<![\w-])-(?=\d)", "−", text)


# ------------------------------------------------------------------------------ figures
def figure(fig: Figure, key: str, title: str, read: str) -> None:
    """A title, how to read the figure, the figure, and its numbers with a download."""
    st.markdown(f"##### {title}")
    st.caption(read)
    st.altair_chart(fig.chart, width="stretch", theme="streamlit", key=key, alt=fig.alt)
    with st.expander("Show the table"):
        table(fig.table, key, fig.formats)


def table(
    data: pd.DataFrame,
    key: str,
    formats: Mapping[str, str] | None = None,
    names: Mapping[str, tuple[str, str]] | None = None,
) -> None:
    """A table with its download. ``formats``: column -> number format, as on an axis ('.1%', '.2f').
    ``names``: column -> its title and what it means (shown on hover)."""
    formats, names = formats or {}, names or {}
    config = {c: _column(data[c], formats.get(c), *names.get(c, (None, None))) for c in data.columns}
    shown = data.assign(**{c: 100 * data[c] for c in data.columns if formats.get(c, "").endswith("%")})
    st.dataframe(
        shown,
        hide_index=True,
        width="stretch",
        height="auto" if len(shown) > LONG else "content",
        key=f"{key}_table",
        column_config=config,
        placeholder="–",
    )
    stamp = diagnostics.stamp(wiring.results().manifest(), wiring.build_info())
    st.download_button(
        "Download as CSV",
        f"# {stamp.text()}\n{data.to_csv(index=False)}",
        file_name=f"{key}_{stamp.manifest_hash}.csv",
        mime="text/csv",
        key=f"{key}_csv",
        on_click="ignore",
    )


def _column(values: pd.Series, fmt: str | None, title: str | None, meaning: str | None):
    if pd.api.types.is_datetime64_any_dtype(values):
        return st.column_config.DateColumn(title, format="YYYY-MM-DD", help=meaning)
    if fmt is None:
        return st.column_config.Column(title, help=meaning)
    digits = fmt.split(".")[1][0] if "." in fmt else "0"
    percent = "%%" if fmt.endswith("%") else ""  # the table then shows 100 times the value
    return st.column_config.NumberColumn(title, format=f"%.{digits}f{percent}", help=meaning)
