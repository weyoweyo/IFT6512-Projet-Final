"""The switch between English and Chinese, at the top right of every page.

The language is a word of the address (``?lang=zh``), so a link keeps it. Inside the app every control
holds its English value and only shows it in the other language, but the address holds what is shown.
Two things follow. When the language changes, every control must write its word in the address again. And
a link that was copied in one language and opened in the other one has words that no control knows.

In a run that only redraws the page, Streamlit does not know what the browser has just written in the
address: whoever writes a word there sends an old address back and wipes the choice of the visitor. So this
module writes only when the language or the page has changed.
"""

from __future__ import annotations

import streamlit as st

from ..content import language
from ..content.language import EN, LANGUAGES, ZH
from . import show

CHOSEN = "language"  # the control
KEPT = "lang"  # what it said last; also the name in the address
OPEN = "open_page"

language.ask(lambda: st.session_state.get(KEPT, EN))


def settle() -> None:
    """Which language this run speaks. Before anything is drawn: the menu has words too."""
    state = st.session_state
    if KEPT not in state:
        state[KEPT] = ZH if st.query_params.get(KEPT) == ZH else EN
    elif state.get(CHOSEN, state[KEPT]) != state[KEPT]:
        state[KEPT] = state[CHOSEN]
        for name in state.get(show.LINKED, ()):
            if name in state:
                state[name] = state[name]  # Streamlit then writes it again, in the new language


def follow(page) -> None:
    """The words of the address in the language of this run, and the language in the address."""
    state = st.session_state
    if state.get(OPEN) != page.url_path:
        state[OPEN] = page.url_path
        state[show.LINKED] = set()  # the page fills it while it is drawn
    here = language.current()
    if here == ZH and st.query_params.get(KEPT) != ZH:
        st.query_params[KEPT] = ZH
    elif here == EN and KEPT in st.query_params:
        del st.query_params[KEPT]
    given = {k: st.query_params.get_all(k) for k in st.query_params}
    foreign = {k: v for k, v in given.items() if k not in st.session_state and k not in (KEPT, "page")}
    read = {k: [language.option(word) for word in words] for k, words in foreign.items()}
    if read != foreign:  # a value can be given to a control that is not drawn yet only with its page
        st.switch_page(page, query_params=given | read)


def draw() -> None:
    st.session_state[CHOSEN] = st.session_state[KEPT]
    with st.container(horizontal=True, horizontal_alignment="right"):
        st.segmented_control(
            "Language / 语言",
            list(LANGUAGES),
            format_func=LANGUAGES.get,
            required=True,
            key=CHOSEN,
            label_visibility="collapsed",
        )
