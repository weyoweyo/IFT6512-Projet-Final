"""The 30 instruments, their order and their attributes (spec 01 §1, spec 10 §2).

Every array in the project uses the order of :data:`TICKERS` (index 0 to 29).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SECTOR = ("XLK", "XLF", "XLE", "XLV", "XLI", "XLP", "XLY", "XLU", "XLB")
COUNTRY = ("EWC", "EWG", "EWU", "EWA", "EWH", "EWS", "EWT", "EWY", "FXI")
COMMODITY = ("GLD", "SLV", "USO", "UNG", "DBB", "DBA")
INDEX_FUT = ("ES=F", "NKD=F")
RATES_FUT = ("ZT=F", "ZF=F", "ZN=F", "ZB=F")
ETFS = SECTOR + COUNTRY + COMMODITY
FUTURES = INDEX_FUT + RATES_FUT
TICKERS: tuple[str, ...] = ETFS + FUTURES
N = len(TICKERS)
IX = {t: i for i, t in enumerate(TICKERS)}

#: auxiliary series: roll proxies and dividend yields, regime and kernel, roll yield
AUX = ("SPY", "EWJ", "^VIX", "CL=F", "NG=F")
ALL_DOWNLOAD = TICKERS + AUX

IS_ETF = np.array([t in ETFS for t in TICKERS])
IS_FUT = ~IS_ETF

#: Equity markets used by BETA, CARRY and COUNTRY (spec 03 table)
EQUITY_MARKETS = INDEX_FUT + COUNTRY

#: Sleeve universes (spec 03 §1)
SLEEVES = ("BETA", "TREND", "CARRY", "COUNTRY", "SECTOR")
UNIVERSE: dict[str, tuple[str, ...]] = {
    "BETA": EQUITY_MARKETS + RATES_FUT + COMMODITY,
    "TREND": INDEX_FUT + RATES_FUT + COMMODITY,
    "CARRY": EQUITY_MARKETS + RATES_FUT + ("GLD", "SLV", "USO", "UNG"),
    "COUNTRY": EQUITY_MARKETS,
    "SECTOR": SECTOR,
}

#: Net-exposure classes (rows 1-3 of A, spec 10 §2)
CLASS_EQUITY = SECTOR + COUNTRY + INDEX_FUT
CLASS_TREASURY = RATES_FUT
CLASS_COMMODITY = COMMODITY

#: Currency rows (rows 4-11 of A). FXI holds Hong Kong listed shares.
CURRENCIES = ("CAD", "EUR", "GBP", "AUD", "HKD", "SGD", "TWD", "KRW")
CURRENCY_OF = {
    "EWC": "CAD",
    "EWG": "EUR",
    "EWU": "GBP",
    "EWA": "AUD",
    "EWH": "HKD",
    "FXI": "HKD",
    "EWS": "SGD",
    "EWT": "TWD",
    "EWY": "KRW",
}

#: Treasury future -> zero-coupon maturity of its repair proxy (spec 01 §6)
ZERO_MATURITY = {"ZT=F": 2.0, "ZF=F": 4.0, "ZN=F": 7.0, "ZB=F": 15.0}


def idx(names: tuple[str, ...] | list[str]) -> np.ndarray:
    """Positions of the given tickers in :data:`TICKERS`."""
    return np.array([IX[t] for t in names], dtype=int)


@dataclass(frozen=True)
class Masks:
    """Boolean masks over the 30 instruments."""

    etf: np.ndarray
    fut: np.ndarray


MASKS = Masks(etf=IS_ETF, fut=IS_FUT)
