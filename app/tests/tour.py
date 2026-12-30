"""A tour of the app: every page, with every view and branch that a visitor can open.

Used by the tests of the two languages, which look at all the texts and not at single ones.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field

import streamlit as st
import test_app_pages as app
from google.protobuf.json_format import MessageToDict
from lab import STORE
from streamlit.testing.v1 import AppTest

from spmm_app import runtime, wiring
from spmm_app.content import backtest_lab, lab, language
from spmm_app.content.methods import METHODS
from spmm_app.services import variants
from spmm_app.views import frame, pages
from spmm_app.views.lab import decision

CALM, STRESS = "2013-07-03 calm", "2016-02-10 stress"
NEEDS_HISTORY = "backtests:"  # stops with a backtest: the market history of the study's laptop


@dataclass(frozen=True)
class Stop:
    """A place of the tour: a page, its address, and what is pressed there, in that order. ``where``: on
    the study's laptop, on the public site, or in a browser with the visitor's own market history."""

    name: str
    page: str
    query: Mapping[str, str | list[str]] = field(default_factory=dict)
    press: tuple[Callable[[AppTest], AppTest], ...] = ()
    where: str = "laptop"


def button(key: str) -> Callable[[AppTest], AppTest]:
    """Press a button by its key, or by the start of its English label."""

    def do(at: AppTest) -> AppTest:
        said = language.t(key) if key in KNOWN else key
        found = [b for b in at.button if b.key == key or b.label.startswith(said)]
        return found[0].click().run()

    return do


KNOWN = ("Solve", "Run", "Solve them again here")


def group(key: str, value) -> Callable[[AppTest], AppTest]:
    return lambda at: next(c for c in at.button_group if c.key == key).set_value(value).run()


def stops() -> Iterator[Stop]:
    for p in pages.PAGES:
        yield Stop(p.path, p.path)
    yield from _study()
    yield from _results()
    yield from _lab()


def _study() -> Iterator[Stop]:
    yield Stop("signals, calm", "signals", {"week": CALM, "instrument": "XLK"})
    yield Stop("signals, stress", "signals", {"week": STRESS, "instrument": "GC=F"})
    yield Stop("limits, large", "limits", {"week": CALM, "instrument": "ZN=F", "size": "$5,000M"})
    yield Stop("limits, stress", "limits", {"week": STRESS, "instrument": "XLK", "size": "$10M"})
    yield Stop("scenarios, high VIX", "scenarios", {"vix": "45"})
    for m in METHODS:
        for w in (CALM, STRESS):
            yield Stop(f"methods, {m}, {w}", "methods", {"method": m, "week": w})
        yield Stop(f"methods, {m} beside", "methods", {"method": m, "with": "B3" if m != "B3" else "SP-MS"})
        yield Stop(f"measures, {m}", "measures", {"book_of": m, "week": CALM, "level": "80%"})


def _results() -> Iterator[Stop]:
    for period in ("Validation", "Test"):
        for page in ("scoreboard", "reliability"):
            yield Stop(f"{page}, {period}, three", page, {"period": period, "methods": ["B1", "CC", "SP-MS"]})
            yield Stop(f"{page}, {period}, one", page, {"period": period, "methods": ["SP"]})
        for page in ("performance", "costs", "books"):
            for m in METHODS:
                yield Stop(f"{page}, {period}, {m}", page, {"period": period, "method": m})
        for m in ("SP", "SP-CVaR", "SP-MS"):
            yield Stop(f"risk, {period}, {m}", "risk", {"period": period, "var_method": m})
        yield Stop(f"risk, {period}, two", "risk", {"period": period, "methods": ["B1", "SP"]})
    for name in ("Chance constraint", "Sample size", "Value of scenarios", "Risk aversion"):
        yield Stop(f"stochastic, {name}", "stochastic", {"experiment": name})
    for name in ("Number of stages", "Random trees"):
        yield Stop(f"stochastic, {name}", "stochastic", {"experiment": name})
    for check in ("As in the report", "Without the CVaR term", "Adaptive rule as published"):
        for tree in ("2013-01-02", "2018-01-03", "2015-08-26", "2018-12-26"):
            yield Stop(f"algorithms, {check}, {tree}", "algorithms", {"check": check, "tree": tree})


def _lab() -> Iterator[Stop]:
    solve = button("Solve")
    for view in decision.VIEWS:
        then = (button("lab_information"),) if view == "Value of information" else ()
        some = {"solve": ["B1", "SP", "SP-MS"], "week": STRESS, "show": view}
        yield Stop(f"decision, {view}", "decision", some, (solve, *then))
    for m in METHODS:
        for view in ("Trades", "Scenarios", "Model"):
            one = {"solve": [m], "show": view, "cc_form": "B", "start": "cash"}
            yield Stop(f"decision, {view}, {m} alone", "decision", one, (solve,))
    for view in ("Trades", "Model"):
        yield Stop(f"decision, {view}, CC", "decision", {"solve": ["CC"], "show": view}, (solve,))
    for e in lab.EXAMPLES:
        yield Stop(f"decision, {e.name}", "decision", {}, (button(f"example_{e.name}"),))
    changed = {
        "theta": "1.0",
        "q_CARRY": "0.0",
        "eps": "5.0",
        "cc_form": "B",
        "cap_from_tree": "false",
        "size": "$5bn",
        "solve": ["SP"],
    }
    yield Stop("decision, changed", "decision", changed, (solve,))
    yield Stop("decision, nothing chosen", "decision", {}, (group("solve", []), solve))
    for name in variants.FAMILIES:
        for look in ("Wealth", "Leverage"):
            yield Stop(f"variants, {name}, {look}", "variants", {"setting": name, "look": look})
    short = {"window": ["2013-01", "2013-02"], "run": ["B2", "SP", "SP-CVaR"]}
    yield Stop(f"{NEEDS_HISTORY} as in the study", "backtests", short, (button("Run"),))
    own = short | {"theta": "1.0", "size": "$50M"}
    for look in backtest_lab.LOOKS:
        steps = (button("Run"), group("run_look", look))
        yield Stop(f"{NEEDS_HISTORY} own settings, {look}", "backtests", own, steps)
    yield Stop("about, solved again", "about", {}, (button("Solve them again here"),))
    yield Stop("site: about", "about", where="site")
    yield Stop("site: backtests", "backtests", where="site")
    yield Stop("site: decision, CC", "decision", {"solve": ["CC"], "week": STRESS}, (solve,), "site")
    yield Stop("laptop without data: backtests", "backtests", where="no data")
    quick = {"window": ["2013-01", "2013-01"], "run": ["B2", "CC"]}
    yield Stop(f"{NEEDS_HISTORY} in a browser", "backtests", quick, (button("Run"),), "own data")
    long = {"run": ["SP-MS"], "lam_ms": "0.0"}
    yield Stop(f"{NEEDS_HISTORY} too long for a browser", "backtests", long, (button("Run"),), "own data")


def without_waits(patch: Callable[[object, str, object], None] = setattr) -> None:
    """The test harness has no timer to bring the run after a message."""

    def at_once(work: Callable[[], None]) -> None:
        work()
        st.rerun()

    patch(frame, "announce", lambda key, message: language.t(message) and None)  # asked for, not shown
    patch(frame, "after_the_paint", at_once)


def visit(stop: Stop, lang: str = language.EN) -> AppTest:
    """The page after the last step. The harness presses the buttons outside of a run, where no session
    says the language: it is fixed here for the whole visit."""
    asked, current, decisions = language._source[0], runtime.current, wiring.decisions
    language.ask(lambda: lang)
    if stop.where in ("site", "own data"):
        runtime.current = lambda: runtime.Runtime(runtime.BROWSER, "3.14.2", "emscripten")
    if stop.where in ("site", "no data"):
        wiring.decisions = lambda: STORE
    try:
        at = app.open_app(stop.page, **stop.query, **({"lang": lang} if lang != language.EN else {}))
        for press in stop.press:
            at = press(at)
    finally:
        language.ask(asked)
        runtime.current, wiring.decisions = current, decisions
    return at


def protos(at: AppTest) -> Iterator[tuple[str, dict]]:
    """Everything that Streamlit sends to the screen, in order: (kind, content)."""

    def walk(node) -> Iterator[tuple[str, dict]]:
        proto = getattr(node, "proto", None)
        if proto is not None:
            yield type(node).__name__, MessageToDict(proto)
        for child in getattr(node, "children", {}).values():
            yield from walk(child)

    yield from walk(at._tree)


def dump(at: AppTest) -> list[str]:
    return [json.dumps([kind, content], ensure_ascii=False, sort_keys=True) for kind, content in protos(at)]
