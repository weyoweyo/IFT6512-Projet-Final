"""What every page shares: the tab title, the stamp at the foot, the message shown before a wait."""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from .. import content, wiring
from ..content.language import t
from ..ports import PortError
from ..services import diagnostics
from . import switch


def run(page) -> None:
    """Run a page between its tab title and the stamp.

    The stamp is drawn first and placed last: once a page stops or starts a new run, Streamlit
    draws nothing more, and the stamp must be there however a page ends.
    """
    st.set_page_config(page_title=f"{page.title} · {t(content.APP_NAME)}", layout="wide")
    body = st.container()
    footer()
    with body:
        switch.draw()
        try:
            page.run()
        except PortError as exc:  # a file is missing or changed: name it, and show no number from it
            st.error(t("This page cannot be shown. {fault}", fault=str(exc)))


def footer() -> None:
    """The notice and the stamp: which code, settings, results and commit the page comes from."""
    try:
        stamp = diagnostics.stamp(wiring.results().manifest(), wiring.build_info()).text()
    except PortError as exc:
        stamp = f"version unknown ({exc})"
    st.divider()
    st.caption(f"{t(content.NOTICE)}  \n{stamp} · [{t('source code')}]({content.REPOSITORY_URL})")


SHOWN = "shown"
TICK = 0.15  # seconds before the run that does the slow work
WAITS = "waits"  # how many waits this session has had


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
    st.info(t(message))

    after_the_paint(lambda: state.update({key: SHOWN}))
    st.stop()


def after_the_paint(work: Callable[[], None]) -> None:
    """Let the browser paint what this run has drawn, then do ``work`` and draw the page again.

    Streamlit names a fragment by its function and its place on the page, so two waits in a row would
    share a name, and calls of the first timer that are still in the queue would end the second wait
    before anything is painted. The number in the name makes each wait a fragment of its own: only a
    timer that the browser started after it received this run can end it.
    """
    state = st.session_state
    state[WAITS] = state.get(WAITS, 0) + 1
    calls = []

    def next_run() -> None:
        calls.append(1)
        if len(calls) > 1:  # the first call is made by the run that draws the page
            work()
            st.rerun()

    next_run.__qualname__ += str(state[WAITS])
    st.fragment(next_run, run_every=TICK)()
