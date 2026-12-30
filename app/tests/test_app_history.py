"""The lab on a machine that has the prepared data: the store against the study's own engine.

Everything here needs ``data/processed``, so it runs on the author's machine and is skipped in CI.
"""

from __future__ import annotations

from dataclasses import fields, replace
from pathlib import Path

import numpy as np
import pytest
from lab import DATES, RESULTS, STORE, largest_difference

import build_bundle
import build_store
from spmm_app.content.methods import METHODS
from spmm_app.engine import EngineAdapter
from spmm_app.ports import CASH, STUDY, DecisionRequest, PortError

pytestmark = pytest.mark.data
REPO = Path(__file__).resolve().parents[2]
SIZES = (10e6, 100e6, 1e9)


@pytest.fixture(scope="module")
def history() -> EngineAdapter:
    return EngineAdapter(store=RESULTS)


@pytest.fixture(scope="module")
def study():
    """The study's own context, as its experiments load it."""
    from spmm.experiments.common import load_context

    return load_context()


def weeks(study, date: str, nav: float, cfg=None):
    """The same week from the store and from the study's engine, with a starting book that is not empty."""
    from spmm.market import Market
    from spmm.methods import Engine

    changes = cfg or {}
    engine, j = STORE._decision_store().engine(DecisionRequest.of(date, "SP", **changes))
    market = study.market
    if changes:
        market = Market.from_panel(study.market.panel, engine.cfg)
    x0 = np.random.default_rng(j).normal(size=30) * 0.02
    theirs = Engine(market, study.signals, engine.settings)
    return engine.week(j, nav, x0, {}), theirs.week(j, nav, x0, {})


def assert_same(a, b, names: tuple[str, ...]) -> None:
    for name in names:
        ours, wanted = np.asarray(getattr(a, name), float), np.asarray(getattr(b, name), float)
        assert ours.shape == wanted.shape and np.allclose(ours, wanted, rtol=1e-14, atol=1e-16), name


# ------------------------------------------------------------------------------ the pieces written again
@pytest.mark.parametrize("nav", SIZES)
@pytest.mark.parametrize("cfg", [{}, {"cost_multiplier": 3.0, "trade_share": 0.05, "leverage": 2.5}], ids=str)
def test_limits_costs_and_scenarios_are_those_of_the_study(study, nav: float, cfg: dict) -> None:
    for date in DATES:
        mine, theirs = weeks(study, date, nav, cfg)
        a, b = mine.inputs(), theirs.inputs()
        assert_same(a, b, ("x0", "alpha", "c", "f", "M", "M0", "Sigma", "holdings"))
        assert_same(a.limits, b.limits, ("Bp", "Bm", "vbar", "xbar", "omega", "leverage_cap"))
        for n in build_store.SIZES:
            assert_same(mine.sample(a.alpha, n), theirs.sample(b.alpha, n), ("R", "sigma", "p"))


@pytest.mark.parametrize("nav", SIZES)
def test_the_tree_of_the_multistage_model_is_that_of_the_study(study, nav: float) -> None:
    from spmm.methods import make

    for date in DATES:
        (tree, d), (their_tree, their_d) = (make("SP-MS").tree_inputs(w) for w in weeks(study, date, nav))
        assert_same(tree, their_tree, ("Rex", "p", "R0", "parent", "stage"))
        assert_same(d, their_d, tuple(f.name for f in fields(d)))


# ------------------------------------------------------------------------------ the study's own engine
@pytest.mark.parametrize("start", [CASH, STUDY])
def test_both_sources_give_the_same_books(history, start: str) -> None:
    assert history.decide(DecisionRequest.of(DATES[0], "B1")).source == "the market history on this machine"
    for method in METHODS:
        dates = ["2014-01-08", "2018-12-19"] if method == "CC" else DATES
        assert largest_difference(history, method, dates, start) <= 1e-12


def test_the_history_offers_every_decision_of_validation(history) -> None:
    dates = history.dates()
    assert len(dates) == 365 and set(DATES) < {d.date for d in dates}
    assert dates[0].date == "2013-01-02" and dates[-1].date < "2020"
    assert sum(d.stressed for d in dates) == 11
    with pytest.raises(PortError, match="not a decision day"):
        history.decide(DecisionRequest.of("2020-03-18", "SP"))


def test_another_fund_size_rebuilds_the_costs_of_the_sleeves(history) -> None:
    """The one known difference between the store and the history (memo 20 §4): SP-MS at another size."""
    asked = DecisionRequest.of("2017-01-04", "SP-MS", nav=1e9)
    mine, theirs = STORE._decision_store(), history._the_history()
    (a, j), (b, _) = mine.engine(asked), theirs.engine(asked)
    assert (b.signals.kappa[j] > a.signals.kappa[j]).all()
    assert np.allclose(a.signals.gamma[j], b.signals.gamma[j])
    small = DecisionRequest.of("2017-01-04", "SP", nav=1e9)  # the other methods do not see it
    assert np.abs(STORE.decide(small).book - history.decide(small).book).max() <= 1e-12


def test_data_beyond_validation_stop_the_adapter(study, monkeypatch) -> None:
    from spmm.market import Market

    panel = study.market.panel
    late = replace(study.market, panel=replace(panel, dates=panel.dates + np.timedelta64(30, "D")))
    monkeypatch.setattr(Market, "load", classmethod(lambda cls: late))
    with pytest.raises(PortError, match="the lab stays closed"):
        EngineAdapter(store=RESULTS).dates()


@pytest.mark.parametrize("missing", ["aux|dy|SPY", "aux|gsw|TAU2", "r|XLK", "vix"])
def test_a_panel_with_a_part_missing_is_refused_in_words(missing: str) -> None:
    import io

    import pandas as pd

    file = io.BytesIO()
    pd.read_parquet(REPO / "data" / "processed" / "panel.parquet").drop(columns=missing).to_parquet(file)
    with pytest.raises(PortError, match="not the prepared panel"):
        EngineAdapter(store=RESULTS, panel=file.getvalue()).backtests()


def test_a_few_configurations_stay_ready_and_the_first_one_always(history) -> None:
    source = history._the_history()
    first, before = next(iter(source._ready)), source._ready
    asked = [DecisionRequest.of("2017-01-04", "SP", leverage=x) for x in (2.0, 2.5, 3.0, 3.5)]
    for request in asked:
        engine, _ = source.engine(request)
        assert engine.cfg.limits.leverage == dict(request.changes)["leverage"]
        assert next(iter(source._ready)) == first and len(source._ready) <= 4
    assert source._ready is not before  # replaced, never changed: another visitor may be reading it
    kept = source._ready
    source.engine(asked[-1])
    assert source._ready is kept


def test_solving_writes_nothing_into_the_study(history) -> None:
    protected = build_bundle.protected(REPO)
    before = build_bundle.fingerprint(protected)
    history.decide(DecisionRequest.of("2018-12-26", "SP", nav=3e8, cost_multiplier=2.0, leverage=3.0))
    assert build_bundle.protected(REPO) == protected and build_bundle.fingerprint(protected) == before


# ------------------------------------------------------------------------------ the store is up to date
def test_the_committed_store_is_what_the_study_gives_now(study) -> None:
    js = [study.j_of(date) for date in DATES]
    for name, fresh in (("inputs", build_store._inputs(study, js)), ("sleeves", build_store._sleeves(study))):
        held = RESULTS.arrays(f"lab/{name}")
        assert set(held) == set(fresh)
        assert all(np.array_equal(held[k], v, equal_nan=held[k].dtype.kind == "f") for k, v in fresh.items())


# ------------------------------------------------------------------------------ the lab page on this machine
def test_a_book_is_judged_the_same_with_the_history(history) -> None:
    for method in ("B1", "SP-CVaR", "SP-MS"):
        request = DecisionRequest.of("2016-02-10", method, STUDY)
        ours, theirs = (a.judge(a.decide(request), 100) for a in (STORE, history))
        assert np.abs(ours.loss - theirs.loss).max() < 1e-7 and (ours.broken == theirs.broken).all()
        for name, value in theirs.terms.items():
            assert ours.terms[name] == pytest.approx(value, abs=1e-6, nan_ok=True), (method, name)
    asked = DecisionRequest.of("2016-02-10", "SP", STUDY)
    ours, theirs = STORE.information(asked), history.information(asked)
    assert ours.vss == pytest.approx(theirs.vss, abs=1e-6)
    assert ours.evpi == pytest.approx(theirs.evpi, abs=1e-6)


def test_every_week_of_validation_can_be_solved_here(monkeypatch) -> None:
    import test_app_pages as app

    from spmm_app.views import frame
    from spmm_app.views.lab import decision

    monkeypatch.setattr(frame, "announce", lambda key, message: None)
    at = app.open_app("decision", every="true", week="2013-01-09 calm", solve=["B2", "SP"])
    weeks = next(s for s in at.selectbox if s.key == "week")
    assert len(weeks.options) == 365 and weeks.value == "2013-01-09 calm"
    assert weeks.options[0][:4] == "2013" and weeks.options[-1][:4] == "2019"
    next(b for b in at.button if b.label == "Solve").click().run()
    assert not at.exception and not at.error
    assert "Start: cash, because the study's own books are stored" in app.text_of(at)
    choice = at.session_state[decision.CHOICE]
    assert (choice.date, choice.start) == ("2013-01-09", CASH)
    table = at.dataframe[0].value
    assert list(table.method) == ["B2", "SP"] and "distance" not in table and not at.success
