"""The study's own engine, on a machine that has the prepared data (memo 20 §4 and §7).

Validation only: the study's loader cuts the panel at the end of 2019 unless it is told otherwise,
which this module never does, and the last day is checked again here. Nothing is saved: the signals
are read from the file of the study when the configuration is the study's, and rebuilt in memory
when the visitor changes the fund, the limits, the trade cap or the costs.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from spmm.config import default_config
from spmm.data.calendar import VALIDATION
from spmm.market import Market
from spmm.methods import Engine
from spmm.paths import PROCESSED
from spmm.signals import Signals
from spmm.universe import N

from ..ports import DecisionDate, DecisionRequest, PortError
from .settings import config_of, frozen_settings, settings_of, weighted

KEPT = 4  # configurations whose market and signals stay in memory


class History:
    name = "the market history on this machine"

    def __init__(self, selected: dict, last_day: str) -> None:
        self._frozen = frozen_settings(selected)
        market = Market.load()
        last = market.panel.dates[-1]
        if last > pd.Timestamp(last_day):
            raise PortError(f"the prepared data go to {last.date()}, beyond {last_day}: the lab stays closed")
        self.fund_nav = float(default_config().fund.nav)
        file = PROCESSED / f"signals_{last.date()}_{Signals.cache_key(market)}.npz"
        signals = Signals.load(file) if file.is_file() else Signals.build(market)
        self._ready = {self._key(market.cfg): (market, signals)}
        self._panel = market.panel
        cal = market.cal
        self._j = {str(cal.decision[j].date()): int(j) for j in cal.traded(VALIDATION)}
        self._vix = {day: float(market.panel.vix[cal.dec_pos[j]]) for day, j in self._j.items()}
        self._stress = {day: bool(market.regime(int(cal.dec_pos[j]))) for day, j in self._j.items()}

    @staticmethod
    def _key(cfg) -> str:
        return repr([sorted(cfg.raw[name].items()) for name in ("fund", "limits", "liquidity", "costs")])

    def dates(self) -> tuple[DecisionDate, ...]:
        return tuple(DecisionDate(day, self._vix[day], self._stress[day], "") for day in self._j)

    def number(self, date: str) -> int:
        if date not in self._j:
            raise PortError(f"{date} is not a decision day of 2013–2019")
        return self._j[date]

    def empty_book(self) -> np.ndarray:
        return np.zeros(N)

    def engine(self, request: DecisionRequest, nav: float) -> tuple[Engine, int]:
        j = self.number(request.date)
        cfg = config_of(request)
        if request.nav is not None and request.nav != self.fund_nav:
            cfg = cfg.override(fund={"nav": float(request.nav)})  # the sleeves pay the costs of that size
        key = self._key(cfg)
        if key not in self._ready:
            if len(self._ready) >= KEPT:
                self._ready.pop(list(self._ready)[1])  # the first is the study's own
            market = Market.from_panel(self._panel, cfg)
            self._ready[key] = (market, Signals.build(market))
        market, signals = self._ready[key]
        return Engine(market, weighted(signals, request), settings_of(request, self._frozen)), j
