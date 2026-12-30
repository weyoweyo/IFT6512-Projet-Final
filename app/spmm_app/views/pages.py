"""The list of pages, the menu, and the address of a page on a static host."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import streamlit as st

from ..content.language import t
from . import about, links, switch
from .lab import backtest as backtest_lab
from .lab import decision, variants
from .results import algorithms, books, costs, performance, reliability, risk, scoreboard, stochastic
from .study import (
    backtest,
    data,
    limits,
    measures,
    methods,
    overview,
    practice,
    problem,
    scenarios,
    signals,
    solving,
    workflow,
)

STUDY = "The study"
RESULTS = "Results"
LAB = "Lab"
SECTIONS = (STUDY, RESULTS, LAB)  # order of the menu


@dataclass(frozen=True)
class PageDef:
    path: str  # last part of the address: /<site>/<path>
    title: str
    section: str
    render: Callable[[], None]
    default: bool = False


PAGES = (
    PageDef("overview", "Overview", STUDY, overview.render, default=True),
    PageDef("problem", "Problem", STUDY, problem.render),
    PageDef("data", "Data and universe", STUDY, data.render),
    PageDef("signals", "Signals and forecast", STUDY, signals.render),
    PageDef("limits", "Limits and costs", STUDY, limits.render),
    PageDef("scenarios", "Scenarios", STUDY, scenarios.render),
    PageDef("methods", "Methods", STUDY, methods.render),
    PageDef("solving", "Solving the tree", STUDY, solving.render),
    PageDef("backtest", "Backtest and settings", STUDY, backtest.render),
    PageDef("measures", "Measures", STUDY, measures.render),
    PageDef("workflow", "Workflow", STUDY, workflow.render),
    PageDef("practice", "Real-world use", STUDY, practice.render),
    PageDef("about", "About", STUDY, about.render),
    PageDef("scoreboard", "Scoreboard", RESULTS, scoreboard.render),
    PageDef("performance", "Performance", RESULTS, performance.render),
    PageDef("costs", "Costs and trading", RESULTS, costs.render),
    PageDef("risk", "Risk and limits", RESULTS, risk.render),
    PageDef("books", "Books and attribution", RESULTS, books.render),
    PageDef("stochastic", "Stochastic programming", RESULTS, stochastic.render),
    PageDef("algorithms", "Algorithms", RESULTS, algorithms.render),
    PageDef("reliability", "Reliability", RESULTS, reliability.render),
    PageDef("decision", "Decision lab", LAB, decision.render),
    PageDef("variants", "Saved variants", LAB, variants.render),
    PageDef("backtests", "Backtest lab", LAB, backtest_lab.render),
)


def navigation():
    """Build the menu, follow a deep link if there is one, and return the page to run."""
    switch.settle()
    built = {p.path: st.Page(p.render, title=t(p.title), url_path=p.path, default=p.default) for p in PAGES}
    links.remember(built)
    menu = {t(s): [built[p.path] for p in PAGES if p.section == s] for s in SECTIONS}
    current = st.navigation(menu, expanded=True)
    _follow_deep_link(built)
    switch.follow(current)
    return current


def _follow_deep_link(built: dict) -> None:
    """Open the page named by ``?page=``.

    A static host has no file at ``/<site>/<page>``: it answers with ``404.html``, which sends
    the visitor to ``/<site>/?page=<page>`` with the rest of the query unchanged
    (``app/site/404.html``). An unknown name opens the first page.
    """
    wanted = st.query_params.get("page")
    if wanted is None:
        return
    # every value of a name that is repeated: ?methods=CC&methods=SP
    rest = {k: st.query_params.get_all(k) for k in st.query_params if k != "page"}
    target = built.get(wanted.strip("/").lower())
    if target is None:
        del st.query_params["page"]
        return
    st.switch_page(target, query_params=rest)
