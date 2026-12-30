"""How a figure and a table are shown, on every page: a figure always comes with one line that says
how to read it, and with its numbers.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar

import pandas as pd
import streamlit as st

from .. import wiring
from ..charts.figures import Figure
from ..charts.words import translated
from ..content import language
from ..content.language import known, t
from ..content.methods import NAMES
from ..services import diagnostics

LINKED = "linked"  # the controls of the open page whose values stand in the address
LONG = 40  # rows: a longer table scrolls inside its frame
_ABOUT: ContextVar[str] = ContextVar("about", default="")


@contextmanager
def about(text: str) -> Iterator[None]:
    """What the tables drawn inside are: written on the second line of their downloads. A result of the
    lab would otherwise leave the page under the stamp of the study's settings."""
    token = _ABOUT.set(text)
    try:
        yield
    finally:
        _ABOUT.reset(token)


def linked(key: str) -> dict[str, str]:
    """For a control that writes its value in the address, so that a view can be sent as a link."""
    st.session_state.setdefault(LINKED, set()).add(key)
    return {"key": key, "bind": "query-params"}


def name(code: str) -> None:
    """The line under a choice of one method: what its code stands for."""
    st.caption(t("{method}, {name}.", method=code, name=NAMES[code]))


def dark() -> bool:
    return st.context.theme.type == "dark"


# ------------------------------------------------------------------------------ figures
def figure(fig: Figure, key: str, title: str, read: str) -> None:
    """A title, how to read the figure, the figure, and its numbers with a download."""
    title, read = t(title), t(read)
    st.markdown(f"##### {title}")
    st.caption(read)
    if language.current() == language.EN:
        st.altair_chart(fig.chart, width="stretch", theme="streamlit", key=key, alt=fig.alt)
    else:
        spec = translated(fig.chart, known)
        st.vega_lite_chart(spec, width="stretch", theme="streamlit", key=key, alt=f"{title}：{read}")
    with st.expander(t("Show the table")):
        table(fig.table, key, fig.formats)


def table(
    data: pd.DataFrame,
    key: str,
    formats: Mapping[str, str] | None = None,
    names: Mapping[str, tuple[str, str]] | None = None,
) -> None:
    """A table with its download. ``formats``: column -> number format, as on an axis ('.1%', '.2f').
    ``names``: column -> its title and what it means (shown on hover). The download is in English in
    both languages: its columns are the names that the code and the report use."""
    formats, names = formats or {}, names or {}
    config = {c: _column(data[c], formats.get(c), *names.get(c, (None, None))) for c in data.columns}
    shown = data.assign(**{c: 100 * data[c] for c in data.columns if formats.get(c, "").endswith("%")})
    if language.current() != language.EN:
        shown = shown.map(lambda cell: known(cell) if isinstance(cell, str) else cell)
        config |= {
            c: _column(data[c], formats.get(c), known(c), None) for c in data.columns if c not in names
        }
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
        t("Download as CSV"),
        "".join(f"# {line}\n" for line in (stamp.text(), _ABOUT.get()) if line) + data.to_csv(index=False),
        file_name=f"{key}_{stamp.manifest_hash}.csv",
        mime="text/csv",
        key=f"{key}_csv",
        on_click="ignore",
    )


def words(head: Sequence[str], rows: Sequence[Sequence[str]]) -> None:
    """A small table of words, without a download."""
    lines = [head, ["---"] * len(head), *rows]
    st.markdown("\n".join("| " + " | ".join(map(known, cells)) + " |" for cells in lines))


def _column(values: pd.Series, fmt: str | None, title: str | None, meaning: str | None):
    title, meaning = title and t(title), meaning and t(meaning)
    if pd.api.types.is_datetime64_any_dtype(values):
        return st.column_config.DateColumn(title, format="YYYY-MM-DD", help=meaning)
    if fmt is None:
        return st.column_config.Column(title, help=meaning)
    digits = fmt.split(".")[1][0] if "." in fmt else "0"
    percent = "%%" if fmt.endswith("%") else ""  # the table then shows 100 times the value
    return st.column_config.NumberColumn(title, format=f"%.{digits}f{percent}", help=meaning)
