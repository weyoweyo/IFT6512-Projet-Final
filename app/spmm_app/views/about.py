"""About: what the app is, how it was built, and the Diagnostics block (architecture note §7)."""

from __future__ import annotations

import json

import streamlit as st

from .. import content, runtime, wiring
from ..ports import PortError
from ..services import diagnostics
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
do here is sent anywhere.
"""

ON_LAPTOP = """
**How it runs.** This copy runs on a local Streamlit server. The public site runs the same files
in the visitor's browser, without a server.
"""

WAITING = "Reading the saved results, loading the research package and solving two small problems…"
MARK = {diagnostics.OK: "✓ ok", diagnostics.FAIL: "✗ failed", diagnostics.INFO: ""}


def render() -> None:
    here = runtime.current()
    st.title("About")
    st.markdown(WHAT + (IN_BROWSER if here.in_browser else ON_LAPTOP))

    st.header("Diagnostics")
    st.caption("Where the app runs, and whether the code loaded here is the code that produced the results.")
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
    else:
        st.error("The research code or a solver is not as expected here: the lab stays closed.")
    with st.expander("Diagnostics as JSON"):
        facts = diagnostics.as_dict(here, versions, build, frozen, caps, manifest, faults)
        st.code(json.dumps(facts, indent=1), language="json")


def _table(rows: list[diagnostics.Row]) -> None:
    """Item and value; a third column only when a row is a check."""
    checked = any(r.status != diagnostics.INFO for r in rows)
    lines = ["| Item | Value | Check |", "|---|---|---|"] if checked else ["| Item | Value |", "|---|---|"]
    for r in rows:
        cells = [r.item, r.value.replace("|", "/")] + ([MARK[r.status]] if checked else [])
        lines.append("| " + " | ".join(cells) + " |")
    st.markdown("\n".join(lines))
