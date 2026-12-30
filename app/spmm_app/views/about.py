"""About: what the app is, how it was built, and the Diagnostics block (architecture note §7)."""

from __future__ import annotations

import json

import streamlit as st

from .. import content, runtime, wiring
from ..ports import PortError
from ..services import diagnostics
from ..services.references import References
from ..services.replay import replay
from . import frame

WHAT = f"""
**What this is.** A demonstration built on the final project of the course IFT6512
*Programmation stochastique* (Université de Montréal, autumn 2026). It explains the study, shows
its saved results and lets you run its models. The study, its code and its report are in the
[repository]({content.REPOSITORY_URL}).

**What it is not.** The app is not part of the graded work: the report names commit
`{content.REPORT_COMMIT}` of the repository as the version of its code and data, and that commit
holds no app. {content.NOTICE}

**How it was built.** With an AI coding assistant (Claude Code, models Claude Fable 5.2 and Claude
Opus 5.6, December 2026), from specifications approved by the author of the study. The research code is used
unchanged, and automated tests (folder `app/tests` of the repository) must pass before the site
is published.
"""

IN_BROWSER = """
**How it runs.** There is no server behind this page. Python, Streamlit and the two solvers run
in your browser; they are downloaded from a public package CDN at exact versions. Nothing you
do here is sent anywhere. The site is tested in Chrome, Firefox and WebKit, the engine of Safari. The
pages fit the screen of a phone, but the lab is made for a computer and was not tried on a real phone.
"""

ON_LAPTOP = """
**How it runs.** This copy runs on a local Streamlit server. The public site runs the same files
in the visitor's browser, without a server.
"""

WAITING = "Reading the saved results, loading the research package and solving two small problems…"
SOLVING = "Solving seven weekly decisions of the study again, one for each method…"
WHY_REPLAY = """
Seven saved decisions of the study, one for each method, solved again here with the frozen code: the
same inputs and the same book before the decision must give the same book after it.
"""
REPLAY = "replay_asked"
MARK = {diagnostics.OK: "✓ ok", diagnostics.FAIL: "✗ failed", diagnostics.INFO: ""}


def render() -> None:
    here = runtime.current()
    st.title("About")
    st.markdown(WHAT + (IN_BROWSER if here.in_browser else ON_LAPTOP))
    _references()

    st.header("Diagnostics")
    st.caption(
        "Where the app runs, and whether the code loaded here is the code that produced the results. The "
        "code version covers the research code and its configuration; the commit covers the app itself."
    )
    versions, build = runtime.package_versions(), wiring.build_info()
    _table(diagnostics.runtime_rows(here, versions, build))

    frame.announce("about_engine", WAITING)
    try:
        frozen = wiring.decisions().frozen()
        manifest, faults = wiring.results().manifest(), wiring.results().faults()
        caps = wiring.decisions().capabilities()
    except PortError as exc:
        st.error(f"The app cannot be checked: {exc}")
        return
    _table(diagnostics.bundle_rows(manifest, faults, frozen) + diagnostics.engine_rows(caps))
    if faults:
        st.error("Some saved results are not the ones that were built: the pages that need them stay closed.")
    if caps.can_solve:
        st.success("The frozen research code is loaded here, and both solvers return the known answers.")
        replayed = _replay()
    else:
        replayed = []
        st.error("The research code or a solver is not as expected here: the lab stays closed.")
    with st.expander("Diagnostics as JSON"):
        facts = diagnostics.as_dict(here, versions, build, frozen, caps, manifest, faults, replayed)
        st.code(json.dumps(facts, indent=1), language="json")


def _references() -> None:
    try:
        listed = References(wiring.results()).listed()
    except PortError:
        return  # the table below names the file that is missing
    with st.expander(f"References of the study ({len(listed)})"):
        st.markdown("\n".join(f"- {line}" for line in listed))


def _replay() -> list:
    """The button, and its answer once it has been asked for (kept for the session)."""
    st.subheader("The study's decisions, solved again")
    st.markdown(WHY_REPLAY)
    state = st.session_state
    if state.get(REPLAY) is None:
        if not st.button("Solve them again here"):
            return []
        state[REPLAY] = "asked"
    if state[REPLAY] == "asked":
        frame.announce("about_replay", SOLVING)
        try:
            state[REPLAY] = list(replay(wiring.decisions()))
        except PortError as exc:
            for name in (REPLAY, "about_replay"):
                state.pop(name, None)  # or every later run of the page would fail in the same way
            st.error(f"The decisions cannot be solved again: {exc}.")
            st.button("Try again", on_click=state.update, args=({REPLAY: "asked"},))
            return []
    _table(diagnostics.replay_rows(state[REPLAY]))
    if all(r.same for r in state[REPLAY]):
        st.success("The seven books found here are the books that the study saved.")
    else:
        st.error("A book found here is not the one that the study saved: do not trust the lab here.")
    return state[REPLAY]


def _table(rows: list[diagnostics.Row]) -> None:
    """Item and value; a third column only when a row is a check."""
    checked = any(r.status != diagnostics.INFO for r in rows)
    lines = ["| Item | Value | Check |", "|---|---|---|"] if checked else ["| Item | Value |", "|---|---|"]
    for r in rows:
        cells = [r.item, r.value.replace("|", "/")] + ([MARK[r.status]] if checked else [])
        lines.append("| " + " | ".join(cells) + " |")
    st.markdown("\n".join(lines))
