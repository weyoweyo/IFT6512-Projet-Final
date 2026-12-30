"""The list of pages, the menu, and the address of a page on a static host."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import streamlit as st

from . import about, overview
from .results import algorithms, books, costs, performance, reliability, risk, scoreboard, stochastic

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
    PageDef("about", "About", STUDY, about.render),
    PageDef("scoreboard", "Scoreboard", RESULTS, scoreboard.render),
    PageDef("performance", "Performance", RESULTS, performance.render),
    PageDef("costs", "Costs and trading", RESULTS, costs.render),
    PageDef("risk", "Risk and limits", RESULTS, risk.render),
    PageDef("books", "Books and attribution", RESULTS, books.render),
    PageDef("stochastic", "Stochastic programming", RESULTS, stochastic.render),
    PageDef("algorithms", "Algorithms", RESULTS, algorithms.render),
    PageDef("reliability", "Reliability", RESULTS, reliability.render),
)


def navigation():
    """Build the menu, follow a deep link if there is one, and return the page to run."""
    built = {p.path: st.Page(p.render, title=p.title, url_path=p.path, default=p.default) for p in PAGES}
    menu = {s: [built[p.path] for p in PAGES if p.section == s] for s in SECTIONS}
    current = st.navigation({s: pages for s, pages in menu.items() if pages}, expanded=True)
    _follow_deep_link(built)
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
