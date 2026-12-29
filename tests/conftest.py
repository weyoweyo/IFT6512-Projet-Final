"""Shared fixtures.

Tests marked ``data`` need the frozen panel in data/processed/ (scripts 00 and 01);
they are skipped when it is missing. No test reads a test-period row: the market is
always loaded without ``allow_test``.
"""

from __future__ import annotations

import numpy as np
import pytest

from spmm.limits import N_ROWS, Limits
from spmm.models.common import N_INST, WeekInputs
from spmm.paths import ROOT
from spmm.scenarios import ScenarioSet

HAVE_PANEL = (ROOT / "data" / "processed" / "panel.parquet").exists()


def pytest_collection_modifyitems(config, items):
    skip = pytest.mark.skip(reason="frozen panel missing: run scripts/00_download.py and scripts/01_panel.py")
    for item in items:
        if "data" in item.keywords and not HAVE_PANEL:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def market():
    from spmm.market import Market

    return Market.load()


@pytest.fixture(scope="session")
def signals(market):
    from spmm.signals import Signals

    return Signals.load_or_build(market)


@pytest.fixture(scope="session")
def engine(market, signals):
    from spmm.methods import Engine

    return Engine(market, signals)


def one_instrument(
    x_cap: float,
    v_cap: float,
    cost: float = 0.0,
    leverage: float = 4.0,
    vbar_today: float | None = None,
    M: float = 0.05,
    M0: float = 1.0,
) -> WeekInputs:
    """A week with one tradable instrument (slot 0) and 29 instruments capped at zero.

    Row 1 of the limits is the leverage row omega |x| / L with omega = 1.
    """
    Bp = np.zeros((N_ROWS, N_INST))
    Bp[0, 0] = 1.0 / leverage
    e0 = np.r_[1.0, np.zeros(N_INST - 1)]
    lim = Limits(Bp=Bp, Bm=Bp.copy(), vbar=v_cap * e0, xbar=x_cap * e0, omega=e0, leverage_cap=leverage)
    return WeekInputs(
        x0=np.zeros(N_INST),
        alpha=np.zeros(N_INST),
        limits=lim,
        c=np.full(N_INST, cost),
        f=np.zeros(N_INST),
        M=M,
        M0=M0,
        vbar_today=None if vbar_today is None else vbar_today * e0,
    )


def scenarios(r: list[float], sigma: list[float]) -> ScenarioSet:
    R = np.zeros((len(r), N_INST))
    R[:, 0] = r
    return ScenarioSet(
        R=R, sigma=np.asarray(sigma, float), p=np.full(len(r), 1.0 / len(r)), days=np.arange(len(r))
    )
