"""Spec 15 honesty checks: dates, ledger, frozen settings, the locked test period."""

from __future__ import annotations

import json

import pandas as pd
import pytest

import spmm.experiments.common as common
import spmm.experiments.e4 as e4
from spmm.methods import make

CALM = [
    "2013-01-02",
    "2013-07-03",
    "2014-01-08",
    "2014-07-02",
    "2015-01-07",
    "2015-07-01",
    "2016-01-06",
    "2016-07-06",
    "2017-01-04",
    "2017-07-05",
    "2018-01-03",
    "2018-07-03",
]
STRESS = [
    "2014-10-15",
    "2015-08-26",
    "2015-09-02",
    "2015-09-09",
    "2015-09-30",
    "2016-01-13",
    "2016-01-20",
    "2016-02-10",
    "2018-02-07",
    "2018-10-24",
    "2018-12-19",
    "2018-12-26",
]


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """Ledger, results and selected.json in a temporary folder."""
    for mod in (common, e4):
        for name, value in (
            ("RESEARCH_LOG", tmp_path / "RESEARCH_LOG.md"),
            ("RESULTS", tmp_path / "results"),
            ("SELECTED", tmp_path / "results" / "selected.json"),
        ):
            if hasattr(mod, name):
                monkeypatch.setattr(mod, name, value)
    return tmp_path


@pytest.mark.data
def test_the_24_dates(market):
    d = common.the_24_dates(market, market.cfg)
    assert list(d[d.kind == "calm"].date.dt.strftime("%Y-%m-%d")) == CALM
    assert list(d[d.kind == "stress"].date.dt.strftime("%Y-%m-%d")) == STRESS
    assert d[d.date == pd.Timestamp("2015-08-26")].vix.iloc[0] == pytest.approx(30.3, abs=0.05)


@pytest.mark.data
def test_validation_run_writes_its_ledger_line_first(sandbox):
    ctx = common.load_context()
    res = common.validation_run(ctx, make("ZERO"), label="test", max_weeks=2)
    lines = (sandbox / "RESEARCH_LOG.md").read_text().splitlines()
    start = [ln for ln in lines if "| start |" in ln]
    end = [ln for ln in lines if "| end |" in ln]
    assert len(start) == 1 and len(end) == 1 and "ZERO" in start[0]
    assert len(res.weekly) == 2


def test_update_selected_refuses_once_frozen(sandbox):
    common.update_selected(b=0.3, tau=252.0)
    sel = e4.freeze()
    assert sel["frozen"] and sel["code_version"] == common.code_version()
    with pytest.raises(RuntimeError, match="frozen"):
        common.update_selected(lam=0.1)


def test_test_run_is_locked(sandbox):
    with pytest.raises(RuntimeError, match="locked"):
        e4.run_test(unlock=False)
    with pytest.raises(RuntimeError, match="not frozen"):
        e4.run_test(unlock=True)  # nothing frozen yet


def test_test_run_refuses_a_changed_code_version(sandbox):
    common.update_selected(b=0.3)
    e4.freeze()
    path = sandbox / "results" / "selected.json"
    sel = json.loads(path.read_text())
    sel["code_version"] = "000000000000"
    path.write_text(json.dumps(sel))
    with pytest.raises(RuntimeError, match="code changed"):
        e4.run_test(unlock=True)


def test_test_run_refuses_a_second_time(sandbox):
    common.update_selected(b=0.3)
    e4.freeze()
    path = sandbox / "results" / "selected.json"
    sel = json.loads(path.read_text())
    sel["test_run_done"] = "2026-01-01"
    path.write_text(json.dumps(sel))
    with pytest.raises(RuntimeError, match="already"):
        e4.run_test(unlock=True)
