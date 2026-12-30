"""The lab: what a visitor asks for, how the solved books are judged, and what the pages say about them."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import streamlit as st
import test_app_pages as app
from lab import CONTROLS, DATES, RESULTS, SAME, STORE

from spmm.config import default_config
from spmm.methods import Settings
from spmm.scenarios import weighted_cvar, weighted_var
from spmm_app.content import lab as said
from spmm_app.content.methods import METHODS
from spmm_app.engine import EngineAdapter
from spmm_app.ports import CASH, FUND_SIZE, KNOBS, STUDY, DecisionRequest, PortError, Range
from spmm_app.services import decisions, lab, variants
from spmm_app.views import frame
from spmm_app.views.lab import controls, decision

REPO = Path(__file__).resolve().parents[2]
STRESS = "2015-08-26"
QUICK = [m for m in METHODS if m != "CC"]
FROZEN = lab.frozen_values(RESULTS)


def solved(choice: lab.Choice) -> dict[str, lab.Solved]:
    out = {}
    for m in choice.methods:
        d = STORE.decide(choice.request(m))
        out[m] = lab.Solved(
            d, STORE.judge(d, choice.n), lab.study_book(STORE.saved(choice.date, m), choice.start)
        )
    return out


def ask(date: str = STRESS, methods=QUICK, start: str = STUDY, nav=None, **changes) -> lab.Choice:
    return lab.choose(RESULTS, date, methods, start, nav, FROZEN | changes)


@pytest.fixture(scope="module")
def answer() -> dict[str, lab.Solved]:
    return solved(ask())


# ------------------------------------------------------------------------------ judged like the study
@pytest.mark.parametrize("method", QUICK)
def test_a_book_is_judged_as_the_study_judged_it(method: str) -> None:
    """The builder of the bundle computed these numbers with its own code, from the saved runs."""
    stored, terms = RESULTS.arrays("lab/explained"), RESULTS.table("lab/terms")
    k, differs = METHODS.index(method), 0
    for i, date in enumerate(DATES):
        judged = STORE.judge(STORE.decide(DecisionRequest.of(date, method, STUDY)), 100)
        row = terms[(terms.date == date) & (terms.method == method)].iloc[0]
        for name, value in judged.terms.items():
            assert value == pytest.approx(float(row[name]), abs=1e-6, nan_ok=True), (date, name)
        if method == "SP-MS":  # the store keeps the view of its own model, the lab that of the fund
            differs += np.abs(judged.loss - stored["loss"][i, k]).max() > 1e-6
            continue
        assert np.abs(judged.loss - stored["loss"][i, k]).max() < 1e-7
        assert (judged.broken == stored["broken"][i, k].astype(bool)).all()
    assert (differs > 0) == (method == "SP-MS")


def test_cc_is_judged_as_the_study_judged_it() -> None:
    date, k = "2014-01-08", METHODS.index("CC")  # its integer program is fast on this week
    judged = STORE.judge(STORE.decide(DecisionRequest.of(date, "CC", STUDY)), 100)
    stored = RESULTS.arrays("lab/explained")
    assert np.abs(judged.loss - stored["loss"][DATES.index(date), k]).max() < 1e-7


def test_the_loss_of_a_scenario_without_a_broken_limit_is_arithmetic(answer) -> None:
    s = answer["B2"]
    d = s.decision
    engine, j = STORE._decision_store().engine(d.request)
    scenarios = engine.week(j, d.nav, d.start).sample(d.forecast, 100)
    today = d.unit_cost @ np.abs(d.trades) + d.short_fee @ np.maximum(-d.book, 0)
    simple = today - scenarios.R @ d.book
    held = ~s.judged.broken
    assert 0 < held.sum() < 100
    assert np.allclose(s.judged.loss[held], simple[held], atol=1e-12)
    assert (s.judged.loss[~held] > simple[~held]).all()  # a forced trade costs something


def test_the_value_of_information_is_that_of_the_experiments() -> None:
    """From cash: E2d, three fund sizes. From the book of SP: E2b, with the price on CVaR."""
    for r in RESULTS.table("exp_value_size").itertuples():
        found = STORE.information(DecisionRequest.of(str(r.date)[:10], "SP", CASH, float(r.nav)))
        for name in ("RP", "EEV", "WS", "VSS", "EVPI"):
            assert getattr(found, name.lower()) == pytest.approx(getattr(r, f"{name}_bp"), abs=1e-6)
    along = RESULTS.table("exp_value")
    for r in along[along.date.isin(DATES)].itertuples():
        found = STORE.information(ask(r.date).information())
        assert (found.scenarios, found.lam) == (100, r.lam)
        for name in ("RP", "EEV", "WS", "VSS", "EVPI", "VSS_lam"):
            assert getattr(found, name.lower()) == pytest.approx(getattr(r, f"{name}_bp"), abs=1e-5)


def test_without_a_price_on_cvar_there_is_no_second_vss() -> None:
    found = STORE.information(ask(lam=0.0, n=50).information())
    assert found.vss_lam is None and found.scenarios == 50
    assert found.ws <= found.rp + 1e-9 and found.rp <= found.eev + 1e-9


def test_a_solver_that_gives_up_is_an_answer_and_not_a_crash(monkeypatch) -> None:
    from spmm.models import twostage
    from spmm.models.solve import SolverError

    def stop(*_, **__):
        raise SolverError("HiGHS status: Infeasible")

    monkeypatch.setattr(twostage, "solve", stop)
    with pytest.raises(PortError, match="found no answer"):
        STORE.decide(DecisionRequest.of(STRESS, "SP"))


# ------------------------------------------------------------------------------ what is asked
def test_the_form_starts_at_the_settings_of_the_study() -> None:
    cfg = default_config()
    chosen = {k: v for k, v in RESULTS.manifest().settings.items() if k not in ("b", "tau", "admissible_eps")}
    study = Settings.defaults(cfg).with_(**chosen)
    for name, value in FROZEN.items():
        if name in Settings.__dataclass_fields__:
            assert value == getattr(study, name), name
    assert FROZEN["leverage"] == cfg.limits.leverage and FROZEN["trade_share"] == cfg.liquidity.trade_share
    assert FROZEN["cost_multiplier"] == cfg.costs.cost_multiplier == 1.0
    assert set(FROZEN) == set(KNOBS) == set(said.CONTROLS)
    assert ask().as_in_the_study and ask().changes == {}
    assert controls.SIZES["as in the study"] is None and "\\$100M" in said.SIZE and cfg.fund.nav == 100e6
    assert all(v is None or FUND_SIZE.holds(v) for v in controls.SIZES.values())


@pytest.mark.parametrize("method", METHODS)
def test_a_method_is_asked_only_what_it_reads(method: str) -> None:
    """A setting that is left out of its request does not change its book, and one that is in it can."""
    base = {"cc_form": "B"} if method == "CC" else {}  # the integer program is slow, and reads the same
    left_out = [k for k in KNOBS if k not in (*lab.FUND, *lab.OWN[method])]
    assert left_out
    for date in (STRESS, "2016-02-10"):
        book = STORE.decide(DecisionRequest.of(date, method, STUDY, **base)).book
        for name in left_out:
            changed = DecisionRequest.of(date, method, STUDY, **base, **{name: CONTROLS[name][0]})
            assert (STORE.decide(changed).book == book).all(), name


def test_a_change_goes_to_the_methods_that_read_it() -> None:
    choice = ask(methods=METHODS, lam=0.1, eps=0.05, theta=1.0)
    assert choice.changes == {"lam": 0.1, "eps": 0.05, "theta": 1.0} and not choice.as_in_the_study
    asked = {m: dict(choice.request(m).changes) for m in METHODS}
    assert asked["B1"] == asked["B2"] == asked["B3"] == asked["SP"] == {"theta": 1.0}
    assert asked["CC"] == {"theta": 1.0, "eps": 0.05} and asked["SP-CVaR"] == {"theta": 1.0, "lam": 0.1}
    assert dict(choice.information().changes) == {"theta": 1.0, "lam": 0.1}
    assert lab.unused(choice) == []
    assert lab.unused(ask(methods=["B1", "CC"], lam=0.1, eps=0.05, n=50)) == ["lam"]


def test_the_form_must_give_every_setting() -> None:
    with pytest.raises(PortError, match="differ"):
        lab.choose(RESULTS, STRESS, ["SP"], CASH, None, {k: v for k, v in FROZEN.items() if k != "lam"})


def test_every_example_can_be_asked_and_solved() -> None:
    names = [e.name for e in said.EXAMPLES]
    assert len(set(names)) == len(names)
    for e in said.EXAMPLES:
        assert set(e.methods) <= set(METHODS) and "CC" not in e.methods  # one click must not mean a long wait
        assert e.view in decision.VIEWS and set(e.settings) <= set(KNOBS)
        size = controls.SIZES[e.size] if e.size else None
        start = decision.STARTS[e.start] if e.start else STUDY
        found = solved(ask(methods=e.methods, start=start, nav=size, **e.settings))
        assert list(found) == list(e.methods)
    assert list(said.VIEWS) == list(decision.VIEWS)


# ------------------------------------------------------------------------------ what the texts claim
def test_what_the_texts_of_the_lab_claim() -> None:
    assert "SP-CVaR opens no position in any of the 24 weeks" in said.START
    assert len(DATES) == 24 and all((STORE.saved(d, "SP-CVaR").from_cash == 0).all() for d in DATES)

    free = solved(ask(methods=["SP", "SP-CVaR"], start=CASH, lam=0.0, lam_ms=0.0))  # the third example
    assert (free["SP"].decision.book == free["SP-CVaR"].decision.book).all()
    assert np.abs(free["SP"].decision.book).sum() > 1
    assert free["SP-CVaR"].distance > 1  # the study's own setting opens nothing

    traded = {c: pd.DataFrame(0.0, DATES, ["B2", "B3", "SP-CVaR"]) for c in (1.0, 3.0)}  # the fourth
    for cost, table in traded.items():
        for date in DATES:
            for m in table:
                choice = ask(date, [m], cost_multiplier=cost)
                table.loc[date, m] = np.abs(STORE.decide(choice.request(m)).trades).sum()
    assert (traded[3.0].sum() / traded[1.0].sum()).between(0.25, 0.40).all()
    assert traded[3.0].loc[STRESS, "B2"] == pytest.approx(traded[1.0].loc[STRESS, "B2"])
    assert STORE.decide(DecisionRequest.of(STRESS, "B2", STUDY)).usage_before.max() > 1


def test_the_evpi_is_large_in_every_week() -> None:
    along = RESULTS.table("exp_value")
    assert along.EVPI_bp.min() > 50 * along.VSS_bp.max()


# ------------------------------------------------------------------------------ the tables
def test_the_summary_adds_up(answer) -> None:
    t = lab.summary(answer).set_index("method")
    for m, s in answer.items():
        d, row = s.decision, t.loc[m]
        assert row.gain == pytest.approx(1e4 * float(d.forecast @ d.book))
        assert row.leverage == pytest.approx(4 * d.usage[0]) and row.leverage <= 4 + 1e-6
        terms = s.judged.terms
        assert row.cost == pytest.approx(terms["cost_bp"] + terms["fee_bp"], abs=1e-9)
        assert row.distance <= 30 * SAME
        assert row.cvar == pytest.approx(weighted_cvar(s.judged.loss, np.full(100, 0.01), 0.95))


def test_the_tables_show_what_was_solved(answer) -> None:
    books = lab.books(answer, RESULTS)
    tickers = [r["ticker"] for r in RESULTS.facts("universe")["instruments"]]
    for m, s in answer.items():
        shown = books[books.method == m].set_index("instrument").value
        full = pd.Series(s.decision.book, index=tickers)
        assert (shown == full[shown.index]).all() and full.drop(shown.index).abs().max() < lab.SEEN
        orders = lab.trades(s, RESULTS)
        assert np.allclose(orders.after - orders.before, orders.trade)
        assert orders.cost.sum() == pytest.approx(s.judged.terms["cost_bp"], abs=0.05)
        assert orders.of_cap.max() <= 1 + 1e-6
    order = [tickers.index(t) for t in books.instrument]
    assert order == sorted(order)

    limits = lab.limits(answer, RESULTS)
    assert limits.value.min() >= 0 and limits.value.max() <= 1 + 1e-6 and len(limits) % len(answer) == 0
    tails = lab.tails(answer, 0.9).set_index("method")
    p = np.full(100, 0.01)
    for m, s in answer.items():
        assert tails.loc[m, "var"] == pytest.approx(weighted_var(s.judged.loss, p, 0.9))
        assert tails.loc[m, "cvar"] == pytest.approx(weighted_cvar(s.judged.loss, p, 0.9))
    assert len(lab.outcomes(answer)) == 100 * len(answer)


def test_a_trade_at_its_cap_is_counted() -> None:
    big = solved(ask(methods=["SP"], nav=5e9))["SP"]
    trades, _ = lab.at_a_cap(big)
    of_cap = np.abs(big.decision.trades) / big.decision.trade_cap
    assert trades == int((of_cap > 1 - 1e-6).sum()) > 0
    assert lab.trades(big, RESULTS).of_cap.max() == pytest.approx(1.0)


def test_the_worth_and_the_advice_are_those_of_the_methods_page(answer) -> None:
    for m, s in answer.items():
        page = decisions.explain(RESULTS, STRESS, m)
        assert np.allclose(lab.worth(s).value, page.worth.value, atol=1e-6)
        assert list(lab.worth(s).step) == list(page.worth.step)
    table, cap = lab.advice(answer["SP-MS"])
    assert np.allclose(table.weight, page.advice.weight, atol=1e-6) and cap == pytest.approx(page.cap)
    assert lab.advice(answer["SP"]) is None
    assert all(value and "nan" not in value for s in answer.values() for _, value in lab.reported(s))


# ------------------------------------------------------------------------------ the page
@pytest.fixture
def no_wait(monkeypatch) -> None:
    """The test harness has no timer to bring the run after a message."""
    monkeypatch.setattr(frame, "announce", lambda key, message: None)


def drawn(at) -> dict[str, object]:
    return {e.key: e for e in at if getattr(e, "key", None) in {*KNOBS, "week", "start", "size", "solve"}}


def shown(at) -> pd.DataFrame:
    return at.dataframe[0].value.set_index("method")


def test_a_solve_with_the_settings_of_the_study_shows_its_books(no_wait) -> None:
    at = app.open_app("decision")
    assert not at.exception and at.info[0].value.startswith("Press **Solve**") and not at.dataframe
    next(b for b in at.button if b.label == "Solve").click().run()
    assert not at.exception and not at.error
    assert at.success[0].value.startswith("These are the books that the study saved")
    assert list(shown(at).index) == ["B2", "B3", "SP-CVaR"] and shown(at).distance.max() <= 30 * SAME
    assert app.charts(at) and dict(at.query_params) == {}


def test_only_a_book_of_cc_that_is_as_good_is_excused(monkeypatch) -> None:
    """Another processor can stop the search of CC at a neighbour. A worse book is a fault."""
    choice = ask(methods=("CC",))
    s = solved(choice)["CC"]
    d = s.decision

    def cost(book: np.ndarray) -> float:
        fees = d.unit_cost @ np.abs(book - d.start) + d.short_fee @ np.maximum(-book, 0.0)
        return 1e4 * float(fees - d.forecast @ book)

    ways = [sign * 1e-6 * row for row in np.eye(len(d.book)) for sign in (1, -1)]
    dearest = max(ways, key=lambda way: cost(d.book + way))

    def moved(bp: float) -> lab.Solved:
        """The book with one position moved until it costs the model ``bp`` more."""
        way = dearest * bp / (cost(d.book + dearest) - cost(d.book))
        assert cost(d.book + way) - cost(d.book) == pytest.approx(bp, rel=1e-3)
        return replace(s, decision=replace(d, book=d.book + way))

    assert lab.as_good(s) and lab.as_good(moved(0.005)) and not lab.as_good(moved(0.05))
    shown = []
    for name in ("success", "info", "error"):
        monkeypatch.setattr(st, name, lambda text, name=name, **k: shown.append((name, text)))
    decision._check(choice, {"CC": moved(0.005)})
    decision._check(choice, {"CC": moved(0.05)})
    decision._check(choice, {"SP": moved(0.005)})  # no other method has such an excuse
    assert [name for name, _ in shown] == ["info", "error", "error"]


def test_a_download_of_the_lab_says_that_it_is_an_exploration(no_wait, monkeypatch) -> None:
    files = []
    monkeypatch.setattr(st, "download_button", lambda label, data, **k: files.append(data))
    at = app.open_app("decision", solve="SP", theta="1.0", size="$50M")
    next(b for b in at.button if b.label == "Solve").click().run()
    assert not at.exception and files
    for text in files:
        first, second, header, *_ = text.splitlines()
        assert first.startswith("# code version") and "," in header and not header.startswith("#")
        assert second == (
            "# exploration in the lab, in-sample, not a result of the study; week of 2015-08-26; "
            "changed: theta=1.0; nav=50000000.0"
        )
    files.clear()
    app.open_app("scoreboard")
    assert files and all(not text.splitlines()[1].startswith("#") for text in files)


def test_a_failed_value_of_information_can_be_asked_again(no_wait, monkeypatch) -> None:
    calls, working = [], type(STORE).information

    def first_fails(self, request):
        calls.append(1)
        if len(calls) == 1:
            raise PortError("the solver found no answer")
        return working(self, request)

    monkeypatch.setattr(type(STORE), "information", first_fails)
    at = app.open_app("decision", show="Value of information", solve="SP")
    next(b for b in at.button if b.label == "Solve").click().run()
    next(b for b in at.button if b.label.startswith("Compute")).click().run()
    assert not at.exception and at.error[0].value.endswith("the solver found no answer.")
    next(b for b in at.button if b.label == "Try again").click().run()
    assert not at.exception and not at.error and len(at.metric) >= 2 and len(calls) == 2


@pytest.mark.parametrize("view", list(decision.VIEWS))
def test_every_view_of_a_solve(view: str, no_wait) -> None:
    at = app.open_app("decision", show=view, solve=["B1", "SP", "SP-MS"], week="2016-02-10 stress")
    next(b for b in at.button if b.label == "Solve").click().run()
    assert not at.exception and not at.error and list(shown(at).index) == ["B1", "SP", "SP-MS"]
    if view == "Value of information":
        next(b for b in at.button if b.label.startswith("Compute")).click().run()
        assert not at.exception and [m.label for m in at.metric] == ["VSS", "VSS with λ = 0.05", "EVPI"]
    else:
        assert app.charts(at)
    if view in ("Trades", "Scenarios", "Model"):
        of = next(c for c in at.button_group if c.key == "of")
        of.set_value("B1").run()
        assert not at.exception and "B1, equal-risk rule." in [c.value for c in at.caption]


@pytest.mark.parametrize("name", [n for n in KNOBS if n != "sleeve_weights"])
def test_each_control_reaches_the_request(name: str, no_wait) -> None:
    """A link that fills the control, then Solve: the request holds the new value and has another name."""
    value, method, date = CONTROLS[name]
    asked = {name: value, "cc_form": "B"} if method == "CC" else {name: value}
    query = {k: _in_the_address(k, v) for k, v in asked.items()}
    kind = decisions.dates(RESULTS).set_index("date").kind[date]
    at = app.open_app("decision", solve=method, week=f"{date} {kind}", **query)
    next(b for b in at.button if b.label == "Solve").click().run()
    assert not at.exception and not at.error, [e.value for e in at.error]
    choice = at.session_state[decision.CHOICE]
    assert choice.changes == {k: v for k, v in asked.items() if v != FROZEN[k]}
    assert choice.request(method).key("v") != DecisionRequest.of(date, method, STUDY).key("v")
    assert shown(at).distance.iloc[0] > 1e-4
    assert not at.success  # no claim that these are the books of the study


def _in_the_address(name: str, value: object) -> str:
    if name in controls.PER_CENT:
        return f"{100 * value:g}"
    return str(value).lower() if isinstance(value, bool) else str(value)


def test_the_weight_of_a_sleeve_reaches_the_request(no_wait) -> None:
    at = app.open_app("decision", solve="SP", q_TREND="0")
    next(b for b in at.button if b.label == "Solve").click().run()
    assert not at.exception
    assert at.session_state[decision.CHOICE].changes == {"sleeve_weights": (1.0, 0.0, 1.0, 1.0, 1.0)}
    assert "TREND 0" in app.text_of(at)


def test_no_control_goes_beyond_what_the_lab_allows() -> None:
    at = app.open_app("decision")
    found = drawn(at)
    for name, allowed in KNOBS.items():
        if not isinstance(allowed, Range) or name == "sleeve_weights":
            continue
        scale = 100 if name in controls.PER_CENT else 1
        assert allowed.holds(found[name].min / scale) and allowed.holds(round(found[name].max / scale, 9)), (
            name
        )
    assert found["cost_multiplier"].min == 0.5  # costs are never off
    at = app.open_app("decision", cost_multiplier="0")
    assert drawn(at)["cost_multiplier"].value == 1.0


@pytest.mark.parametrize("example", said.EXAMPLES, ids=lambda e: e.name)
def test_an_example_fills_the_form_and_solves_it(example, no_wait) -> None:
    at = app.open_app("decision", lam="0.1", week="2016-02-10 stress")  # what the visitor had before
    next(b for b in at.button if b.key == f"example_{example.name}").click().run()
    assert not at.exception and not at.error
    choice = at.session_state[decision.CHOICE]
    assert choice.date == "2016-02-10" and choice.methods == example.methods
    assert choice.changes == dict(example.settings)
    assert choice.nav == (controls.SIZES[example.size] if example.size else None)
    assert list(shown(at).index) == list(example.methods)
    assert bool(at.success) == choice.as_in_the_study


def test_an_example_opens_its_view_although_the_page_waited(monkeypatch) -> None:
    """While a solve is announced the answer is not drawn, and a browser then forgets the choice of the view.
    This harness does not forget: the browser test covers that part."""
    announce, keys = frame.announce, []

    def noted(key: str, message: str) -> None:
        keys.append(key)
        announce(key, message)

    monkeypatch.setattr(frame, "announce", noted)
    at = app.open_app("decision", solve="SP")
    for button, view in (("Solve", "Books"), ("A $5bn fund", "Trades")):
        next(b for b in at.button if b.label == button).click().run()
        assert at.info[0].value.startswith("Solving")
        at.session_state[keys[-1]] = frame.SHOWN  # what the timer of the browser does after the paint
        at.run()
        assert not at.exception and at.session_state["show"] == view


def test_the_message_comes_before_the_solve() -> None:
    at = app.open_app("decision", solve="SP")
    next(b for b in at.button if b.label == "Solve").click().run()
    assert not at.exception and not at.dataframe
    assert at.info[0].value.startswith("Solving SP…")
    assert app.content.NOTICE in app.footer(at)  # the foot of the page is there during the wait


def test_no_method_and_an_empty_book_are_said_in_words(no_wait) -> None:
    at = app.open_app("decision", solve="SP-CVaR", start="cash")
    next(b for b in at.button if b.label == "Solve").click().run()
    assert not at.exception and at.info[0].value.startswith("SP-CVaR holds nothing this week")
    for view in decision.VIEWS:
        at.session_state["show"] = view
        at.run()
        assert not at.exception, view
    at = app.open_app("decision")
    next(b for b in at.button_group if b.key == "solve").set_value([])  # read with the click, as in a form
    next(b for b in at.button if b.label == "Solve").click().run()
    assert at.warning[0].value == "Choose at least one method."


def test_a_failed_solve_is_shown_beside_the_others(no_wait, monkeypatch) -> None:
    def decide(self, request):
        if request.method == "B3":
            raise PortError("the solver found no answer (planted)")
        return real(self, request)

    real = EngineAdapter.decide
    monkeypatch.setattr(EngineAdapter, "decide", decide)
    at = app.open_app("decision")
    next(b for b in at.button if b.label == "Solve").click().run()
    assert not at.exception and [e.value for e in at.error] == ["B3: the solver found no answer (planted)"]
    assert list(shown(at).index) == ["B2", "SP-CVaR"]


# ------------------------------------------------------------------------------ the saved variants
def test_the_rule_gives_the_settings_of_the_study() -> None:
    seen = []
    for name, family in variants.FAMILIES.items():
        t = variants.runs(RESULTS, name)
        seen += list(t.run)
        assert t.value.is_monotonic_increasing and t.used.sum() == 1
        used = t[t.used].iloc[0].setting
        assert variants.chosen(t) == (used if family.chooses else None)
        assert said.VARIANT_TEXTS[name]
    runs = RESULTS.table("runs")
    assert sorted(seen) == sorted(runs[runs.family != "final"].run) and len(seen) == 18
    assert default_config().selection.admissible_vol_share == variants.ENOUGH


def test_what_the_texts_of_the_variants_claim() -> None:
    planned, static, b3, cc = (variants.runs(RESULTS, name) for name in variants.FAMILIES)
    assert (planned.value[planned["empty"] == 1] >= 0.1).all() and (planned["empty"] == 1).sum() == 2
    assert planned.leverage.is_monotonic_decreasing
    small = planned.value < 0.1
    assert (planned.breach[small] > static.breach[small]).all()
    assert b3.leverage.is_monotonic_decreasing and b3.volatility.is_monotonic_decreasing
    assert b3[b3.used].index[0] == 0  # the lowest price of the list
    assert cc.leverage.is_monotonic_increasing and cc.breach.is_monotonic_increasing


@pytest.mark.data
def test_the_variants_are_the_saved_tables_of_the_study() -> None:
    names = {"return": "net_annual_return", "volatility": "volatility", "max_drawdown": "max_drawdown"}
    names |= {"cvar": "cvar95", "turnover": "turnover", "breach": "breach_freq", "empty": "empty_share"}
    lam = pd.read_csv(REPO / "results" / "e2c" / "summary.csv")
    saved = {
        "λ of SP-CVaR": lam[lam.recourse],
        "λ without forced trades": lam[~lam.recourse],
        "λ_mv of B3": pd.read_csv(REPO / "results" / "grids" / "b3.csv"),
        "ε of CC": pd.read_csv(REPO / "results" / "grids" / "cc.csv"),
    }
    for name, theirs in saved.items():
        column = variants.FAMILIES[name].column
        t, theirs = variants.runs(RESULTS, name), theirs.sort_values(column).reset_index(drop=True)
        assert np.allclose(t.value, theirs[column])
        for ours, wanted in names.items():
            assert np.allclose(t[ours], theirs[wanted], rtol=1e-12), (name, ours)
        full = t["empty"] < 1
        assert np.allclose(t.sharpe[full], theirs.sharpe[full]) and np.allclose(t.score[full], theirs.S[full])
        assert t.sharpe[~full].isna().all() and t.score[~full].isna().all()


def test_the_lines_of_a_variant_end_where_its_return_says() -> None:
    for name in variants.FAMILIES:
        t, (lines, order) = variants.runs(RESULTS, name), variants.over_time(RESULTS, name, "wealth")
        assert order[-1] == "cash" and sum("(chosen)" in s for s in order) == 1
        weeks = lines.groupby("series").size()
        assert (weeks == 365).all()  # the start and 364 complete weeks
        last = lines.groupby("series").value.last()
        for r in t.rename(columns={"return": "yearly"}).itertuples():
            label = r.setting + (" (chosen)" if r.used else "")
            yearly = last[label] ** (52 / 364) - 1
            assert yearly == pytest.approx(r.yearly, abs=0.002), label


@pytest.mark.parametrize("score, text", [(-6.8042e-06, "−6.8·10⁻⁶"), (0.00907823, "9.1·10⁻³"), (np.nan, "–")])
def test_a_score_is_written_for_a_reader(score: float, text: str) -> None:
    assert variants.scored(score) == text


@pytest.mark.parametrize("look", ["Wealth", "Leverage"])
@pytest.mark.parametrize("name", list(variants.FAMILIES))
def test_the_page_of_the_variants(name: str, look: str) -> None:
    at = app.open_app("variants", setting=name, look=look)
    assert not at.exception and not at.error and len(app.charts(at)) == 1
    assert at.badge if hasattr(at, "badge") else said.EXPLORATION
    why = [m.value for m in at.markdown if m.value.startswith("**Why ")]
    assert len(why) == variants.FAMILIES[name].chooses
