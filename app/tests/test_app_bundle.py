"""The results bundle: its contract, its numbers against the report, and planted faults.

The committed bundle is checked with the build's own checks, which need only files that are in git
(the report's tables and quoted numbers). Each check is then shown to fail on a copy with one fault.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import build_bundle
import build_store
import market_history
from build_bundle import METHODS, PERIODS
from privacy import AT
from spmm.config import default_config
from spmm.data.panel import load_panel
from spmm_app import paths
from spmm_app.bundle import MANIFEST, BundleAdapter
from spmm_app.ports import PortError
from spmm_app.services.books import BLOCK

REPO = Path(__file__).resolve().parents[2]
PRICES = ("price", "close", "volume", "dividend", "adv", "vix")


@pytest.fixture(scope="module")
def bundle() -> BundleAdapter:
    return BundleAdapter()


# ------------------------------------------------------------------------------ the committed bundle
def test_the_bundle_passes_the_checks_of_its_build(bundle) -> None:
    assert build_bundle.check(bundle) == []
    assert build_bundle.check_texts(bundle) == []


def test_the_bundle_holds_what_the_memo_lists(bundle) -> None:
    files = bundle.manifest().files
    rows = {name: files[f"{name}.parquet"].rows for name in ("runs", "daily", "weekly", "variants_weekly")}
    assert rows == {"runs": 32, "daily": 24353, "weekly": 5047, "variants_weekly": 6570}
    counts = {n: files[f"{n}.parquet"].rows for n in ("instruments", "years", "sharpe", "pairs")}
    assert counts == {"instruments": 420, "years": 98, "sharpe": 14, "pairs": 42}
    assert len([n for n in files if n.startswith("tables/")]) == 14
    assert len(bundle.arrays("books")) == 28
    lab = {n: f for n, f in files.items() if n.startswith("lab/")}
    assert set(lab) == {"lab/dates.parquet", "lab/terms.parquet", *build_store.ARRAYS}
    assert sum(f.bytes for f in lab.values()) <= build_store.BUDGET
    assert sum(f.bytes for n, f in files.items() if n not in lab) <= build_bundle.DISPLAY_BUDGET
    on_disk = {p.relative_to(paths.BUNDLE).as_posix() for p in paths.BUNDLE.rglob("*") if p.is_file()}
    assert on_disk == {*files, MANIFEST}


def test_the_report_tables_are_the_ones_in_git(bundle) -> None:
    for path in (REPO / "results" / "tables").glob("*.csv"):
        assert (paths.BUNDLE / "tables" / path.name).read_bytes() == path.read_bytes()


def test_the_test_period_is_marked_as_read_only_history(bundle) -> None:
    files = bundle.manifest().files
    for name, entry in files.items():
        if name.endswith(".parquet") and "period" in entry.columns:
            has_test = (bundle.table(name.removesuffix(".parquet")).period == "test").any()
            assert entry.recomputable == (not has_test), name
    runs = bundle.table("runs")
    assert (runs.recomputable == (runs.period == "validation")).all()


def test_no_market_history_is_published(bundle) -> None:
    """Strict data policy: no price, return or volume of an instrument by date (progress.md P11)."""
    for name, entry in bundle.manifest().files.items():
        columns = {c.lower() for c in entry.columns}
        known = {"vix"} if name == "lab/dates.parquet" else set()  # on the 24 dates only (memo 20 §3)
        assert not [c for c in columns - known for word in PRICES if word in c.split("_")], name
        if {"ticker", "date"} <= columns:
            pytest.fail(f"{name} gives a number by instrument and date")
    # gains by group of instruments: per year only, since the weekly ones would give weekly returns
    attribution = bundle.manifest().files["attribution.parquet"].columns
    assert "year" in attribution and not {"date", "exe_date", "week_end"} & set(attribution)
    # the book of one week moves with the market when it is not traded: means over four weeks only
    assert {k.rsplit("_", 1)[1] for k in bundle.arrays("books")} == {"book", "exposure"}


def test_the_facts_of_the_study(bundle) -> None:
    facts = bundle.facts("periods")["periods"]
    assert (facts["validation"]["decisions"], facts["test"]["decisions"]) == (365, 356)
    assert (facts["validation"]["stress_decisions"], facts["test"]["stress_decisions"]) == (11, 70)
    universe = bundle.facts("universe")
    assert len(universe["instruments"]) == 30 and len(universe["limits"]) == 24
    # rows 3 and 14 are the two net limits on Treasury futures (scripts/93_report_numbers.py)
    assert [universe["limits"][i] for i in (3, 14)] == [
        "net Treasury futures, long",
        "net Treasury futures, short",
    ]
    log = (REPO / "RESEARCH_LOG.md").read_text(encoding="utf-8")
    ledger = bundle.facts("ledger")
    assert ledger["backtests_logged"] == log.count("| start |")
    kinds = ledger["by_kind"]
    assert ledger["trials"] == len(ledger["log"]) == kinds["full"] + kinds["draws"]


def test_every_reference_of_the_report_is_there_in_plain_text(bundle) -> None:
    source = (REPO / "reports" / "references.bib").read_text(encoding="utf-8")
    refs = bundle.facts("references")
    assert len(refs) == source.count("\n@")
    assert all({"author", "title", "year"} <= set(r) for r in refs.values())
    assert not [k for k, r in refs.items() if set("{}\\") & set(" ".join(r.values()))]
    assert refs["Hoyland2001"]["author"].startswith("Høyland")
    assert refs["Birge2011"]["author"].endswith("François")
    assert refs["Dantzig1955"]["pages"] == "197–206"


# ------------------------------------------------------------------------------ the reader
def copy(tmp_path: Path) -> Path:
    return Path(shutil.copytree(paths.BUNDLE, tmp_path / "bundle"))


def test_one_changed_byte_is_a_named_error(tmp_path: Path) -> None:
    root = copy(tmp_path)
    file = root / "runs.parquet"
    data = bytearray(file.read_bytes())
    data[len(data) // 2] ^= 1
    file.write_bytes(bytes(data))
    changed = BundleAdapter(root)
    with pytest.raises(
        PortError, match=r"runs\.parquet of the results bundle is not the file that was built"
    ):
        changed.table("runs")
    assert len(changed.table("years")) == 98  # the other files still serve
    assert len(changed.faults()) == 1


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        (lambda r: (r / "runs.parquet").unlink(), "is missing"),
        (lambda r: (r / MANIFEST).unlink(), "manifest of the results bundle cannot be read"),
        (lambda r: (r / MANIFEST).write_text("{"), "manifest of the results bundle cannot be read"),
        (lambda r: rewrite(r, lambda m: m.update(schema=99)), "schema 99"),
        (lambda r: rewrite(r, lambda m: m["files"]["runs.parquet"].update(rows=31)), "rows and columns"),
        (lambda r: rewrite(r, lambda m: m["files"].pop("runs.parquet")), "has no file runs"),
    ],
    ids=["missing", "no manifest", "broken manifest", "schema", "rows", "unlisted"],
)
def test_a_broken_bundle_is_a_named_error(tmp_path: Path, damage, message: str) -> None:
    root = copy(tmp_path)
    damage(root)
    with pytest.raises(PortError, match=message):
        BundleAdapter(root).table("runs")


def test_a_page_cannot_change_what_the_next_one_reads(bundle) -> None:
    mine = bundle.table("runs")
    mine["sharpe"] = 99.0
    assert bundle.table("runs").sharpe.max() < 1
    with pytest.raises(ValueError, match="read-only"):
        bundle.arrays("books")["CC_test_book"][0, 0] = 1.0


# ------------------------------------------------------------------------------ planted faults
def rewrite(root: Path, change) -> None:
    file = root / MANIFEST
    data = json.loads(file.read_text(encoding="utf-8"))
    change(data)
    file.write_text(json.dumps(data), encoding="utf-8")


AFTER = pd.Timestamp("2020-03-04")  # a day of the test period


def with_table(root: Path, name: str, change) -> BundleAdapter:
    """A bundle whose table was changed before the manifest was written: its hash is right."""
    table = BundleAdapter(root).table(name)
    change(table)
    blob = build_bundle.encode(table)
    (root / f"{name}.parquet").write_bytes(blob)
    entry = {"sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}
    rewrite(root, lambda m: m["files"][f"{name}.parquet"].update(entry))
    return BundleAdapter(root)


def at(column: str, change, **where):
    """Change one cell: the first row that matches."""

    def apply(t: pd.DataFrame) -> None:
        mask = np.logical_and.reduce([t[k] == v for k, v in where.items()])
        row = t.index[mask][0]
        t.loc[row, column] = change(t.loc[row, column])

    return apply


@pytest.mark.parametrize(
    ("table", "change", "message"),
    [
        ("daily", at("trade_impact", lambda v: v + 1.0, run="final/CC/test"), "the accounts miss"),
        ("runs", at("sharpe", lambda v: v + 1e-6, run="final/CC/test"), "the report has"),
        ("runs", at("volatility", lambda v: v * 1.001, run="lambda/0.02/static"), "differs from the saved"),
        ("runs", at("eps", lambda v: 0.02, run="cc/0.05"), "rows found"),
        ("attribution", at("gain", lambda v: v + 1e-6, kind="asset"), "does not sum to the measure"),
        ("attribution", at("gain", lambda v: v + 1e-6, kind="sleeve"), "does not sum to the measure"),
        ("instruments", at("gain", lambda v: v + 1e-6, ticker="GLD"), "do not agree"),
        ("weekly", at("date", lambda v: AFTER, period="validation"), "outside"),
        (
            "variants_weekly",
            at("date", lambda v: AFTER, run="b3/2"),
            "beyond validation",
        ),
        (
            "pairs",
            at("p", lambda v: v + 1e-6, period="test", first="B3", second="CC"),
            "number of the report",
        ),
        ("pairs", at("p_corrected", lambda v: 0.01, period="test"), "smallest corrected"),
        ("sharpe", at("sharpe", lambda v: -v, run="final/B3/test"), "of the weekly series is"),
        ("weekly", at("drawdown", lambda v: 0.99, run="final/B3/test"), "of the weekly series is"),
    ],
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_a_planted_fault_is_caught(tmp_path: Path, table: str, change, message: str) -> None:
    changed = with_table(copy(tmp_path), table, change)
    assert changed.faults() == []  # the hashes are right: only the checks can see it
    found = build_bundle.check(changed)
    assert any(message in f for f in found), found


def test_a_planted_identifier_in_a_table_is_caught(tmp_path: Path) -> None:
    changed = with_table(
        copy(tmp_path), "runs", at("label", lambda v: f"someone{AT}example.org", period="test")
    )
    assert build_bundle.check_texts(changed) == ["runs.parquet: holds an e-mail address"]


# ------------------------------------------------------------------------------ against the saved results
@pytest.mark.data
def test_a_new_build_gives_the_committed_numbers_and_touches_nothing(tmp_path: Path, bundle) -> None:
    """Cell by cell: the bytes of a Parquet file also carry the version of the library that wrote it."""
    before = build_bundle.fingerprint(build_bundle.protected(REPO))
    new = build_bundle.build(tmp_path / "bundle")
    assert build_bundle.fingerprint(build_bundle.protected(REPO)) == before
    assert list(new.manifest().files) == list(bundle.manifest().files)
    for file, entry in bundle.manifest().files.items():
        name = file.rsplit(".", 1)[0]
        assert new.manifest().files[file].sources == entry.sources
        if file.endswith(".parquet"):
            pd.testing.assert_frame_equal(new.table(name), bundle.table(name), check_exact=True)
        elif file.endswith(".npz"):
            for k, v in bundle.arrays(name).items():
                np.testing.assert_array_equal(new.arrays(name)[k], v, err_msg=f"{file}: {k}")
        else:
            assert new.manifest().files[file].sha256 == entry.sha256, file


def test_a_rebuild_says_what_it_changed(tmp_path: Path, bundle) -> None:
    now = bundle.manifest()
    assert build_bundle.changes(None, now) == ["first build"]
    assert build_bundle.changes(now, now) == ["nothing changed"]
    root = copy(tmp_path)
    rewrite(root, lambda m: (m["files"].pop("lab/dates.parquet"), m["settings"].update(n=99)))
    rewrite(root, lambda m: m["files"]["runs.parquet"].update(sha256="0"))
    before = BundleAdapter(root).manifest()
    assert build_bundle.changes(before, now) == [
        "+ lab/dates.parquet",
        "~ runs.parquet",
        "~ the frozen settings",
    ]


def test_a_folder_that_is_not_a_bundle_is_never_replaced(tmp_path: Path) -> None:
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "precious.txt").write_text("keep")
    with pytest.raises(build_bundle.BundleError, match="left untouched"):
        build_bundle._clear(tmp_path / "notes")
    assert (tmp_path / "notes" / "precious.txt").read_text() == "keep"


@pytest.mark.data
def test_the_accounts_are_copied_and_the_books_are_averaged(bundle) -> None:
    books, daily = bundle.arrays("books"), bundle.table("daily")
    for method in METHODS:
        for period in PERIODS:
            folder = REPO / "results" / "e4" / f"{method}_{period}"
            with np.load(folder / "books.npz") as z:
                means = market_history.by_blocks(z["executed"], BLOCK)
            shown = books[f"{method}_{period}_book"] / 100
            assert np.abs(means - shown).max() <= 0.005 + 1e-9  # rounded to 1% of the NAV
            nav = daily[daily.run == f"final/{method}/{period}"].nav.to_numpy()
            assert (nav == pd.read_parquet(folder / "daily.parquet").nav.to_numpy()).all()


@pytest.mark.data
def test_no_market_history_can_be_worked_back_from_the_books(bundle) -> None:
    """The books of every week gave returns away until the review of 30 December 2026."""
    assert build_bundle.check_history(bundle) == []
    weekly, daily = bundle.table("weekly"), bundle.table("daily")
    exe = pd.DatetimeIndex(weekly[weekly.run == "final/B1/validation"].exe_date)
    panel = load_panel(default_config())
    level = np.cumprod(1 + np.nan_to_num(panel.r), axis=0)[panel.dates.get_indexer(exe)]
    books, navs = [], []
    for method in METHODS:
        with np.load(REPO / "results" / "e4" / f"{method}_validation" / "books.npz") as z:
            books.append(z["executed"])
        nav = daily[daily.run == f"final/{method}/validation"].set_index("date").nav
        navs.append(nav.reindex(exe).to_numpy())
    exact = market_history.share_found(books, navs, level)
    rounded = market_history.share_found([b.round(2) for b in books], navs, level)
    assert exact > 0.3  # the reader of the check does find them when they are there
    assert rounded < market_history.ALLOWED
