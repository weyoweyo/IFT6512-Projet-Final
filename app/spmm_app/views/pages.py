"""The list of pages, the menu, and the address of a page on a static host."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import streamlit as st

from . import about, overview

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
    rest = {k: v for k, v in st.query_params.to_dict().items() if k != "page"}
    target = built.get(wanted.strip("/").lower())
    if target is None:
        del st.query_params["page"]
        return
    st.switch_page(target, query_params=rest)
