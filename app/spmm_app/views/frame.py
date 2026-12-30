"""What every page shares: the tab title, the stamp at the foot, the message shown before a wait."""

from __future__ import annotations

import streamlit as st

from .. import content, wiring
from ..ports import PortError
from ..services import diagnostics


def run(page) -> None:
    """Run a page between its tab title and the stamp.

    The stamp is drawn first and placed last: once a page stops or starts a new run, Streamlit
    draws nothing more, and the stamp must be there however a page ends.
    """
    st.set_page_config(page_title=f"{page.title} · {content.APP_NAME}", layout="wide")
    body = st.container()
    footer()
    with body:
        try:
            page.run()
        except PortError as exc:  # a file is missing or changed: name it, and show no number from it
            st.error(f"This page cannot be shown. {exc}")


def footer() -> None:
    """The notice and the stamp: which code, settings, results and commit the page comes from."""
    try:
        stamp = diagnostics.stamp(wiring.results().manifest(), wiring.build_info()).text()
    except PortError as exc:
        stamp = f"version unknown ({exc})"
    st.divider()
    st.caption(f"{content.NOTICE}  \n{stamp} · [source code]({content.REPOSITORY_URL})")


SHOWN = "shown"
TICK = 0.15  # seconds before the run that does the slow work


def announce(key: str, message: str) -> None:
    """Show ``message`` and come back in a later run, so that it is on screen during a slow call.

    The browser runtime sends nothing to the screen while Python is busy, and a plain
    ``st.rerun()`` starts the next run before the browser has painted. So this run stops here,
    and a timed fragment asks for the next run from the browser's side, after the paint. Call it
    just before the slow call; once the message has been shown, it returns at once.
    """
    state = st.session_state
    if state.get(key) == SHOWN:
        return
    st.info(message)

    @st.fragment(run_every=TICK)
    def next_run() -> None:
        if state.get(key) == "drawn":  # called by the timer: the message has been painted
            state[key] = SHOWN
            st.rerun()
        state[key] = "drawn"  # called once by the run that drew the message

    next_run()
    st.stop()
