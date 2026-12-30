"""The decision store: what it holds, what it may never hold, and the study's books replayed from it."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from lab import DATES, RESULTS, SAME, STORE, largest_difference

import build_store
from spmm_app.content.methods import METHODS
from spmm_app.engine import EngineAdapter
from spmm_app.ports import CASH, FUND_SIZE, KNOBS, STUDY, DecisionRequest, PortError

CALM, STRESS = "2014-01-08", "2018-12-26"


# ------------------------------------------------------------------------------ what is published
def files() -> dict[str, object]:
    held = {name: dict(RESULTS.arrays(name.removesuffix(".npz"))) for name in build_store.ARRAYS}
    return held | {f"lab/{name}.parquet": RESULTS.table(f"lab/{name}") for name in ("dates", "terms")}


def test_the_store_holds_what_is_on_the_list_and_nothing_later_than_2019() -> None:
    assert build_store.contents(files()) == []
    names = {array for allowed in build_store.ARRAYS.values() for array in allowed}
    assert not {"days", "close", "price", "volume", "returns", "Rw"} & names


@pytest.mark.parametrize(
    ("file", "change", "message"),
    [
        ("lab/inputs.npz", lambda f: f.update(days=np.zeros((24, 100))), "not on the list"),
        ("lab/inputs.npz", lambda f: f.update(adv=np.zeros((3300, 30))), "has the shape"),
        ("lab/inputs.npz", lambda f: f.pop("Z"), "misses Z"),
        (
            "lab/sleeves.npz",
            lambda f: f.update(date=np.r_[f["date"][1:], np.datetime64("2020-01-08")]),
            "history goes beyond",
        ),
        (
            "lab/dates.parquet",
            lambda f: f.__setitem__("date", pd.Timestamp("2020-03-18")),
            "date goes beyond",
        ),
        ("lab/dates.parquet", lambda f: f.__setitem__("close", 1.0), "not the table of the 24 dates"),
        ("lab/terms.parquet", lambda f: f.__setitem__("close", 1.0), "seven methods"),
    ],
)
def test_a_planted_leak_is_caught(file: str, change, message: str) -> None:
    held = files()
    change(held[file])
    assert any(message in fault for fault in build_store.contents(held))


def test_the_dates_are_those_of_the_experiments_of_the_report() -> None:
    dates = STORE.dates()
    assert [d.kind for d in dates].count("calm") == [d.kind for d in dates].count("stress") == 12
    used = RESULTS.table("exp_chance").date.astype(str).str[:10]
    assert set(DATES) == set(used)
    assert all(d.stressed == (d.vix >= RESULTS.facts("periods")["vix_stress"]) for d in dates)


# ------------------------------------------------------------------------------ the replay
@pytest.mark.parametrize("start", [STUDY, CASH])
@pytest.mark.parametrize("method", [m for m in METHODS if m != "CC"])  # CC: test_app_store_cc.py
def test_the_store_gives_the_books_of_the_study(method: str, start: str) -> None:
    assert largest_difference(STORE, method, DATES, start) <= SAME


def test_the_saved_books_are_those_of_the_results_pages() -> None:
    weekly, books = RESULTS.table("weekly"), RESULTS.arrays("books")
    for method in METHODS:
        rows = weekly[weekly.run == f"final/{method}/validation"].reset_index()
        for date in DATES:
            w = rows.index[rows.date == pd.Timestamp(date)][0]
            saved = STORE.saved(date, method)
            assert np.abs(books[f"{method}_validation_target"][w] - saved.book).max() < 1e-6
            assert saved.nav == rows.nav_t[w]


@pytest.mark.parametrize("method", [m for m in METHODS if m != "CC"])
def test_the_explained_decisions_are_those_of_the_models(method: str) -> None:
    """The page Methods shows these numbers without a solver: here they are found again with one."""
    stored, terms = RESULTS.arrays("lab/explained"), RESULTS.table("lab/terms")
    k, lam = METHODS.index(method), RESULTS.manifest().settings["lam"]
    for i, date in enumerate(DATES):
        found = STORE.decide(DecisionRequest.of(date, method, STUDY))
        assert np.abs(found.usage - stored["usage"][i, k]).max() < 1e-7
        assert np.abs(found.usage_before - stored["usage_before"][i, k]).max() < 1e-7
        row = terms[(terms.date == date) & (terms.method == method)].iloc[0]
        cost = 1e4 * float(found.unit_cost @ np.abs(found.trades))
        assert row.cost_bp == pytest.approx(cost, abs=1e-6)
        if method != "SP-MS":  # its tree gives other sleeve weights, and so another forecast
            assert row.gain_bp == pytest.approx(1e4 * float(found.forecast @ found.book), abs=1e-6)
        if method == "B1":
            assert np.isnan(row.objective_bp)
        else:
            assert row.objective_bp == pytest.approx(found.info["obj_bp"], abs=1e-6)
            assert row.later_bp > -1e-3  # forced trades and penalties cost something or nothing
        loss = np.sort(stored["loss"][i, k])[::-1]
        if method in ("SP-CVaR", "SP-MS"):  # CVaR at 95% of 100 equally likely weeks: mean of the worst five
            assert row.cvar_bp == pytest.approx(1e4 * lam * loss[:5].mean(), abs=1e-6)
        else:
            assert row.cvar_bp == 0


# ------------------------------------------------------------------------------ what a visitor changes
def solve(method: str, date: str = STRESS, start: str = CASH, nav=None, **changes):
    return STORE.decide(DecisionRequest.of(date, method, start, nav, **changes))


def test_a_decision_says_what_it_did() -> None:
    d = solve("SP", start=STUDY)
    assert d.source == "the 24 stored dates" and d.nav == STORE.saved(STRESS, "SP").nav
    assert d.usage.shape == (24,) and d.usage.max() <= 1 + 1e-7 and d.leverage_limit == 4.0
    assert (np.abs(d.trades) <= d.trade_cap + 1e-9).all() and (np.abs(d.book) <= d.position_cap + 1e-9).all()
    assert np.allclose(d.trades, d.book - d.start) and d.info["forced_share"] >= 0


def test_the_controls_act_on_what_they_name() -> None:
    base = solve("SP")
    dearer = solve("SP", cost_multiplier=3.0)
    assert np.allclose(dearer.unit_cost, 3 * base.unit_cost, rtol=1e-12)
    assert np.allclose(dearer.short_fee, 3 * base.short_fee, rtol=1e-12)
    assert np.allclose(solve("SP", theta=1.0).forecast, 2 * base.forecast, rtol=1e-12)
    assert np.allclose(solve("SP", trade_share=0.05).trade_cap, base.trade_cap / 2, rtol=1e-12)
    assert np.allclose(solve("SP", nav=1e9).trade_cap, base.trade_cap / 10, rtol=1e-12)
    assert (solve("SP", nav=1e9).unit_cost > base.unit_cost).any()
    assert solve("SP", leverage=2.0).leverage_limit == 2.0
    assert np.abs(solve("B3", lam_mv=50.0).book).sum() < np.abs(solve("B3").book).sum()
    assert np.abs(solve("SP-CVaR", lam=0.0).book - base.book).max() <= SAME  # no weight on CVaR is SP


def test_the_sleeve_weights_are_those_of_the_study() -> None:
    q = (1.0, 0.5, 2.0, 0.0, 1.5)
    engine, j = STORE._decision_store().engine(DecisionRequest.of(CALM, "SP"), 1e8)
    week = engine.week(j, 1e8, np.zeros(30))
    assert np.allclose(solve("SP", CALM, sleeve_weights=q).forecast, week.alpha(np.array(q)), atol=1e-15)
    assert (solve("SP", CALM, sleeve_weights=(0.0,) * 5).book == 0).all()  # no forecast, no position
    b1 = solve("B1", CALM).book
    assert (solve("B1", CALM, sleeve_weights=q).book == b1).all()  # B1 uses no forecast


# Each control with a value to try, a method that uses it, and a stored week on which it matters.
CONTROLS = {
    "theta": (1.0, "SP", "2013-01-02"),
    "sleeve_weights": ((1.0, 1.0, 0.0, 1.0, 1.0), "SP", "2013-01-02"),
    "lam": (0.02, "SP-CVaR", "2016-02-10"),
    "lam_mv": (10.0, "B3", "2017-01-04"),
    "lam_ms": (0.0, "SP-MS", "2016-02-10"),
    "beta": (0.9, "SP-CVaR", "2016-02-10"),
    "eps": (0.05, "CC", "2016-01-06"),
    "cc_form": ("B", "CC", "2016-01-06"),
    "n": (250, "SP", "2015-09-09"),
    "n_chance": (100, "CC", "2016-01-06"),
    "H": (2, "SP-MS", "2016-02-10"),
    "tree_no": (7, "SP-MS", "2016-02-10"),
    "cap_from_tree": (False, "SP-MS", "2016-02-10"),
    "leverage": (2.0, "SP", "2013-01-02"),
    "trade_share": (0.2, "SP", "2013-01-02"),
    "cost_multiplier": (2.0, "SP", "2013-01-02"),
}


@pytest.mark.parametrize("name", list(KNOBS))
def test_every_control_changes_the_book(name: str) -> None:
    """No control is a dummy, and none is forgotten in the name of a request."""
    value, method, date = CONTROLS[name]
    asked = DecisionRequest.of(date, method, STUDY, **{name: value})
    frozen = DecisionRequest.of(date, method, STUDY)
    assert asked.key("v") != frozen.key("v") and frozen.key("v") != frozen.key("w")
    assert np.abs(STORE.decide(asked).book - STORE.decide(frozen).book).max() > 1e-4


# ------------------------------------------------------------------------------ what cannot be asked
@pytest.mark.parametrize(
    "changes",
    [
        {"cost_multiplier": 0.0},
        {"cost_multiplier": 0.49},
        {"cost_multiplier": float("nan")},
        {"cost_multiplier": True},
        {"n": 75},
        {"n": 100.0},
        {"cap_from_tree": 1},
        {"cc_form": "C"},
        {"lam": -0.01},
        {"sleeve_weights": (1.0, 1.0)},
        {"sleeve_weights": (1.0, 1.0, 1.0, 1.0, 2.5)},
        {"b": 0.3},  # the kernel of the scenarios needs the whole pool
        {"period": "test"},
        {"nav": FUND_SIZE.high * 2},
        {"start": "yesterday"},
    ],
    ids=str,
)
def test_a_request_outside_the_lab_cannot_be_written_down(changes: dict) -> None:
    with pytest.raises(PortError):
        DecisionRequest.of(CALM, "SP", **changes)


@pytest.mark.parametrize("date", ["2020-03-18", "2013-01-09", "soon"])
def test_another_date_is_refused(date: str) -> None:
    with pytest.raises(PortError, match="not one of the 24 dates"):
        solve("SP", date)
    with pytest.raises(PortError, match="not one of the 24 dates"):
        STORE.saved(date, "SP")


def test_an_unknown_method_is_refused() -> None:
    with pytest.raises(PortError, match="unknown method"):
        STORE.saved(CALM, "SP-XL")


def test_the_whole_pool_is_not_there() -> None:
    engine, j = STORE._decision_store().engine(DecisionRequest.of(CALM, "SP"), 1e8)
    week = engine.week(j, 1e8, np.zeros(30))
    for call in (lambda: engine.raw_pool(j), lambda: week.pool(week.alpha())):
        with pytest.raises(PortError, match="whole pool"):
            call()
    with pytest.raises(PortError, match="holds no draw"):
        week.sample(week.alpha(), 100, replication=1)


def test_a_store_of_another_code_version_is_refused() -> None:
    class Other:
        def manifest(self):
            from dataclasses import replace

            return replace(RESULTS.manifest(), code_version="0" * 12)

    with pytest.raises(PortError, match="another version"):
        EngineAdapter(store=Other(), history=False).dates()
    with pytest.raises(PortError, match="no decision store"):
        EngineAdapter(history=False).dates()
