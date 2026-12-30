"""The study's own engine, where the prepared data are: on the author's machine, or in a file that the
visitor gives to the page (memo 20 §4 and §7).

Validation only: the study's loader cuts the panel at the end of 2019 unless it is told otherwise,
which this module never does, and the last day is checked again here. Nothing is saved: the signals
are read from the file of the study when the configuration is the study's, and rebuilt in memory
when the visitor changes the fund, the limits, the trade cap or the costs.
"""

from __future__ import annotations

import io

import numpy as np
import pandas as pd

from spmm.config import default_config
from spmm.data.calendar import VALIDATION
from spmm.data.panel import Panel, load_panel
from spmm.market import Market
from spmm.methods import Engine
from spmm.paths import PROCESSED
from spmm.signals import Signals
from spmm.universe import N

from ..ports import DecisionDate, DecisionRequest, PortError
from .settings import config_of, frozen_settings, settings_of, weighted

KEPT = 4  # configurations whose market and signals stay in memory


def panel_in(file: bytes) -> Panel:
    """The panel of a file that the visitor gave, cut at the end of 2019 by the study's own loader."""
    try:
        return load_panel(default_config(), path=io.BytesIO(file))
    except Exception as exc:  # whatever a file that is not the panel may cause
        raise PortError(f"this file is not the prepared panel of the project ({type(exc).__name__})") from exc


class History:
    def __init__(self, selected: dict, last_day: str, file: bytes | None = None) -> None:
        """``file``: the content of ``panel.parquet``; without it the file of this machine is read."""
        self.name = "the market history on this machine" if file is None else "the file that you gave"
        self._frozen = frozen_settings(selected)
        market = Market.load() if file is None else Market.from_panel(panel_in(file))
        last = market.panel.dates[-1]
        if last != pd.Timestamp(last_day):  # later: the test years; earlier: weeks would be missing
            raise PortError(
                f"the prepared data end on {last.date()}, not on {last_day}: the lab stays closed"
            )
        self.fund_nav = float(default_config().fund.nav)
        saved = PROCESSED / f"signals_{last.date()}_{Signals.cache_key(market)}.npz"
        known = file is None and saved.is_file()
        signals = Signals.load(saved) if known else Signals.build(market)
        self._ready = {self._key(market.cfg): (market, signals)}
        self._panel = market.panel
        cal = market.cal
        self._j = {str(cal.decision[j].date()): int(j) for j in cal.traded(VALIDATION)}
        self.last = max(self._j.values())  # number of the last decision of validation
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

    def engine(self, request: DecisionRequest) -> tuple[Engine, int]:
        j = self.number(request.date)
        cfg = config_of(request)
        if request.nav is not None and request.nav != self.fund_nav:
            cfg = cfg.override(fund={"nav": float(request.nav)})  # the sleeves pay the costs of that size
        key = self._key(cfg)
        ready = self._ready  # read once: a server may work for another visitor at the same moment
        if key in ready:
            market, signals = ready[key]
        else:
            market = Market.from_panel(self._panel, cfg)
            signals = Signals.build(market)
            first, *others = ready.items()  # the first is the study's own and always stays
            self._ready = dict([first, *others[-(KEPT - 2) :], (key, (market, signals))])
        return Engine(market, weighted(signals, request), settings_of(request, self._frozen)), j
