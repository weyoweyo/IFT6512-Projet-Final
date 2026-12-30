"""Links from a page to another one. The menu is built in ``pages.py``, which knows every page."""

from __future__ import annotations

from collections.abc import Mapping

import streamlit as st

from ..content.language import known, t

_BUILT: dict[str, object] = {}  # path -> page of the menu; the same for every visitor


def remember(built: Mapping[str, object]) -> None:
    _BUILT.update(built)


def to(path: str, label: str, query: Mapping[str, str] | None = None) -> None:
    """A link to the page with that address, and to one of its views if ``query`` says so."""
    if path in _BUILT:  # a page rendered alone, in a test, has no menu
        shown = (
            {name: known(value) for name, value in query.items()} if query else None
        )  # as a control shows it
        st.page_link(_BUILT[path], label=t(label), icon=":material/arrow_forward:", query_params=shown)
