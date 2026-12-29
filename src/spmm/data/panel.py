"""Daily panel of excess returns and the other daily series (spec 01 §5-8).

``build_panel`` turns the frozen raw files into a :class:`Panel`; ``load_panel``
reads the cached panel and applies the **vault**: unless ``allow_test`` is set, every
row after the end of the validation period is removed before any model sees it
(spec 16 §5).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from spmm.config import Config
from spmm.data import download as dl
from spmm.data.calendar import Calendar
from spmm.paths import PROCESSED, RAW, STATIC, ensure
from spmm.universe import ETFS, FUTURES, IX, TICKERS, ZERO_MATURITY, N

log = logging.getLogger(__name__)


class VaultError(RuntimeError):
    """Raised when code asks for test-period data without unlocking the vault."""


# --------------------------------------------------------------------------- raw inputs
@dataclass
class RawData:
    """Everything the panel is built from, already parsed (testable without files)."""

    yahoo: dict[str, pd.DataFrame]
    rf_monthly: pd.Series  # percent per month, PeriodIndex
    gsw: pd.DataFrame  # Svensson parameters
    futures: pd.DataFrame  # data/static/futures.csv, indexed by ticker

    @classmethod
    def from_files(cls, raw=RAW, static=STATIC) -> RawData:
        from spmm.universe import ALL_DOWNLOAD

        yahoo = {t: dl.read_yahoo(t, raw) for t in ALL_DOWNLOAD}
        fut = pd.read_csv(static / "futures.csv").set_index("ticker")
        return cls(yahoo=yahoo, rf_monthly=dl.read_french_monthly(raw), gsw=dl.read_gsw(raw), futures=fut)

    def truncated(self, end: str | pd.Timestamp) -> RawData:
        """The same data cut at ``end`` (truncation tests)."""
        e = pd.Timestamp(end)
        return RawData(
            yahoo={k: v[v.index <= e] for k, v in self.yahoo.items()},
            rf_monthly=self.rf_monthly[self.rf_monthly.index <= e.to_period("M")],
            gsw=self.gsw[self.gsw.index <= e],
            futures=self.futures,
        )


# --------------------------------------------------------------------------- formulas
def daily_rf(rf_monthly_pct: pd.Series, dates: pd.DatetimeIndex) -> pd.Series:
    """rf_d = (1 + RF_m/100)^(1/N_m) - 1 for each trading day of month m (spec 01 §5, D2).

    A month missing from the French file takes the last published rate.
    """
    months = dates.to_period("M")
    n_m = pd.Series(1, index=dates).groupby(months).transform("count").to_numpy()
    rf_m = rf_monthly_pct.reindex(pd.PeriodIndex(months.unique(), freq="M")).ffill()
    if rf_m.isna().any():
        raise ValueError("bill rate missing at the start of the calendar")
    missing = set(months.unique()) - set(rf_monthly_pct.index)
    if missing:
        log.warning("French monthly RF missing for %d months; last rate carried forward", len(missing))
    rate = rf_m.reindex(months).to_numpy() / 100.0
    return pd.Series((1.0 + rate) ** (1.0 / n_m) - 1.0, index=dates, name="rf")


def svensson(T: float | np.ndarray, g: pd.DataFrame) -> pd.Series:
    """Continuously compounded zero yield (fraction) of maturity T from Svensson parameters."""
    a = T / g["TAU1"]
    c = T / g["TAU2"]
    t1 = (1 - np.exp(-a)) / a
    t3 = ((1 - np.exp(-c)) / c - np.exp(-c)).where(g["BETA3"].ne(0) & g["TAU2"].notna(), 0.0)
    y = g["BETA0"] + g["BETA1"] * t1 + g["BETA2"] * (t1 - np.exp(-a)) + g["BETA3"].fillna(0) * t3
    return y / 100.0


def zero_excess_return(T: float, gsw_on_cal: pd.DataFrame, dt: float, h: float = 0.25) -> pd.Series:
    """p_d(T) = T y_{d-1}(T) - (T - dt) y_d(T - dt) - dt y_{d-1}(h) (spec 01 §6)."""
    yT = svensson(T, gsw_on_cal)
    yTm = svensson(T - dt, gsw_on_cal)
    yh = svensson(h, gsw_on_cal)
    return T * yT.shift(1) - (T - dt) * yTm - dt * yh.shift(1)


def _nth_friday(y: int, m: int, k: int) -> pd.Timestamp:
    d = pd.Timestamp(y, m, 1)
    return d + pd.Timedelta(days=(4 - d.day_of_week) % 7 + 7 * (k - 1))


def anchor_date(rule: str, y: int, m: int) -> pd.Timestamp:
    """Anchor day of a quarterly roll (spec 01 §6)."""
    last_bd = pd.Timestamp(y, m, 1) + pd.offsets.BMonthEnd(0)
    if rule == "third_friday":
        return _nth_friday(y, m, 3)
    if rule == "second_friday":
        return _nth_friday(y, m, 2)
    if rule == "last_business_day":
        return last_bd
    if rule == "last_business_day_minus_7":
        return last_bd - 7 * pd.offsets.BDay()
    raise ValueError(f"unknown roll rule {rule}")


def roll_windows(rule: str, dates: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    """Boolean masks (window, anchor) on ``dates``.

    The window is the anchor day and the next trading day; when the anchor is not a
    trading day, the first trading day after it and the one after that.
    """
    window = np.zeros(len(dates), bool)
    anchor = np.zeros(len(dates), bool)
    for y in range(dates[0].year, dates[-1].year + 1):
        for m in (3, 6, 9, 12):
            p = dates.searchsorted(anchor_date(rule, y, m))
            if p < len(dates):
                anchor[p] = True
                window[p] = True
                if p + 1 < len(dates):
                    window[p + 1] = True
    return window, anchor


def hedge_ratio(f: pd.Series, p: pd.Series, window: np.ndarray, length: int, min_obs: int) -> pd.Series:
    """beta_d = Cov_250(f, p)/Var_250(p) on non-window days, lagged one day (spec 01 §6).

    Before enough history exists the ratio is 1 (the proxy itself). [GEN]
    """
    ok = (~window) & f.notna().to_numpy() & p.notna().to_numpy()
    fc, pc = f[ok], p[ok]
    beta = fc.rolling(length, min_periods=min_obs).cov(pc) / pc.rolling(length, min_periods=min_obs).var()
    return beta.reindex(f.index).ffill().shift(1).fillna(1.0)


def repaired_futures_return(
    raw_ret: pd.Series, proxy: pd.Series, window: np.ndarray, length: int, min_obs: int
) -> tuple[pd.Series, pd.Series]:
    """r = beta * p on window days, raw return otherwise (D1)."""
    beta = hedge_ratio(raw_ret, proxy, window, length, min_obs)
    rep = raw_ret.where(~window, beta * proxy)
    rep = rep.where(raw_ret.notna())  # never create a return before the first date
    return rep, beta


def quote_price(close: pd.Series, splits: pd.Series) -> pd.Series:
    """P^quote_d = Close_d x product of split ratios dated after d (spec 01 §7)."""
    ratio = splits.fillna(0.0).where(splits.fillna(0.0) > 0, 1.0)
    after = ratio[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    return close * after


def trailing_dividend_yield(df: pd.DataFrame, days: int = 365) -> pd.Series:
    """Dividends over the trailing ``days`` calendar days divided by Close."""
    return df["Dividends"].fillna(0.0).rolling(f"{days}D").sum() / df["Close"]


# --------------------------------------------------------------------------- panel
@dataclass
class Panel:
    """Daily arrays on the trading calendar, in the order of ``TICKERS``."""

    dates: pd.DatetimeIndex
    r: np.ndarray  # (T, 30) excess returns; NaN before an instrument's first date
    rf: np.ndarray  # (T,) bill rate per day
    close: np.ndarray  # (T, 30) Close, forward-filled
    p_quote: np.ndarray  # (T, 30) quoted (unadjusted) price
    dv: np.ndarray  # (T, 30) dollar volume (NaN on days without data)
    vix: np.ndarray  # (T,)
    roll_window: np.ndarray  # (T, 30) bool, futures only
    roll_anchor: np.ndarray  # (T, 30) bool, futures only
    repair_beta: np.ndarray  # (T, 30) hedge ratio of the roll repair (1 for ETFs)
    aux: pd.DataFrame = field(repr=False)  # dividend yields, EWJ total return, front futures, curve

    @property
    def T(self) -> int:
        return len(self.dates)

    def first_pos(self) -> np.ndarray:
        """Position of each instrument's first return."""
        ok = ~np.isnan(self.r)
        return np.where(ok.any(0), ok.argmax(0), self.T)

    def calendar(self, cfg: Config) -> Calendar:
        return Calendar.build(
            self.dates, cfg.sample.start, cfg.sample.end, cfg.periods.validation_start, cfg.periods.test_start
        )

    def truncate(self, end: str | pd.Timestamp) -> Panel:
        k = int(self.dates.searchsorted(pd.Timestamp(end), side="right"))
        return Panel(
            self.dates[:k],
            self.r[:k],
            self.rf[:k],
            self.close[:k],
            self.p_quote[:k],
            self.dv[:k],
            self.vix[:k],
            self.roll_window[:k],
            self.roll_anchor[:k],
            self.repair_beta[:k],
            self.aux.iloc[:k],
        )

    # ---- persistence
    def to_frame(self) -> pd.DataFrame:
        cols = {}
        for name in ("r", "close", "p_quote", "dv", "roll_window", "roll_anchor", "repair_beta"):
            arr = getattr(self, name)
            for i, t in enumerate(TICKERS):
                cols[f"{name}|{t}"] = arr[:, i].astype(float)
        cols["rf"] = self.rf
        cols["vix"] = self.vix
        df = pd.DataFrame(cols, index=self.dates)
        aux = self.aux.add_prefix("aux|")
        return pd.concat([df, aux], axis=1)

    @classmethod
    def from_frame(cls, df: pd.DataFrame) -> Panel:
        def block(name: str) -> np.ndarray:
            return df[[f"{name}|{t}" for t in TICKERS]].to_numpy(float)

        aux = df[[c for c in df.columns if c.startswith("aux|")]].copy()
        aux.columns = [c[4:] for c in aux.columns]
        return cls(
            pd.DatetimeIndex(df.index),
            block("r"),
            df["rf"].to_numpy(float),
            block("close"),
            block("p_quote"),
            block("dv"),
            df["vix"].to_numpy(float),
            block("roll_window").astype(bool),
            block("roll_anchor").astype(bool),
            block("repair_beta"),
            aux,
        )


def build_panel(raw: RawData, cfg: Config) -> Panel:
    """Build the daily panel from parsed raw data (spec 01 §4-8)."""
    spy = raw.yahoo[cfg.sample.calendar_ticker]
    dates = spy.index[
        (spy.index >= pd.Timestamp(cfg.sample.history_start)) & (spy.index <= pd.Timestamp(cfg.sample.end))
    ]
    dates = pd.DatetimeIndex(dates.unique().sort_values())
    T = len(dates)
    rf = daily_rf(raw.rf_monthly, dates)

    def on_cal(t: str, col: str, ffill: bool = False) -> pd.Series:
        s = raw.yahoo[t][col]
        s = s[~s.index.duplicated(keep="last")]
        s = s.reindex(dates)
        if ffill:
            first = raw.yahoo[t].index.min()
            s = s.ffill().where(dates >= first)
        return s

    r = np.full((T, N), np.nan)
    close = np.full((T, N), np.nan)
    pq = np.full((T, N), np.nan)
    dv = np.full((T, N), np.nan)
    window = np.zeros((T, N), bool)
    anchor = np.zeros((T, N), bool)
    beta_arr = np.ones((T, N))

    # ETFs: total return minus the bill rate
    for t in ETFS:
        i = IX[t]
        adj = on_cal(t, "Adj Close", ffill=True)
        missing = int(
            raw.yahoo[t]["Adj Close"].reindex(dates)[dates >= raw.yahoo[t].index.min()].isna().sum()
        )
        if missing:
            log.warning("%s: %d trading days without a close (forward-filled)", t, missing)
        r[:, i] = (adj.pct_change(fill_method=None) - rf).to_numpy()
        c = on_cal(t, "Close", ffill=True)
        close[:, i] = c.to_numpy()
        splits = raw.yahoo[t]["Stock Splits"].reindex(dates).fillna(0.0)
        pq[:, i] = quote_price(c, splits).to_numpy()
        dv[:, i] = (on_cal(t, "Close") * on_cal(t, "Volume")).to_numpy()

    # proxies for the roll repair
    spy_ex = on_cal("SPY", "Adj Close", ffill=True).pct_change(fill_method=None) - rf
    ewj_tr = on_cal("EWJ", "Adj Close", ffill=True).pct_change(fill_method=None)
    ewj_ex = ewj_tr - rf
    gsw_cal = raw.gsw.reindex(dates.union(raw.gsw.index)).ffill().reindex(dates)
    dt = float(cfg.roll.zero_dt)
    for t in FUTURES:
        i = IX[t]
        spec = raw.futures.loc[t]
        c = on_cal(t, "Close", ffill=True)
        close[:, i] = c.to_numpy()
        pq[:, i] = c.to_numpy()
        dv[:, i] = (on_cal(t, "Close") * on_cal(t, "Volume") * float(spec["dollars_per_point"])).to_numpy()
        raw_ret = c.pct_change(fill_method=None)
        if spec["proxy"] == "SPY":
            proxy = spy_ex
        elif spec["proxy"] == "EWJ":
            proxy = ewj_ex
        else:
            proxy = zero_excess_return(ZERO_MATURITY[t], gsw_cal, dt, float(cfg.roll.financing_maturity))
        w, a = roll_windows(str(spec["roll_anchor"]), dates)
        rep, beta = repaired_futures_return(
            raw_ret, proxy, w, int(cfg.roll.beta_window), int(cfg.roll.beta_min_obs)
        )
        r[:, i] = rep.to_numpy()
        window[:, i] = w
        anchor[:, i] = a
        beta_arr[:, i] = beta.to_numpy()

    dy_days = int(cfg.sleeves.carry_dy_days)
    aux = pd.DataFrame(index=dates)
    for t in ("SPY", "EWJ") + tuple(x for x in ETFS if x.startswith("EW") or x == "FXI"):
        df = raw.yahoo[t]
        aux[f"dy|{t}"] = (
            trailing_dividend_yield(df, dy_days).reindex(dates.union(df.index)).ffill().reindex(dates)
        )
    aux["ewj_tr"] = ewj_tr
    for t in ("CL=F", "NG=F"):
        px = on_cal(t, "Close")
        aux[f"front|{t}"] = px.where(px > 0).ffill()  # non-positive prices treated as missing
    for col in ("BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2"):
        aux[f"gsw|{col}"] = gsw_cal[col]
    vix = on_cal("^VIX", "Close", ffill=True).to_numpy()

    return Panel(dates, r, rf.to_numpy(), close, pq, dv, vix, window, anchor, beta_arr, aux)


def panel_path() -> str:
    return str(PROCESSED / "panel.parquet")


def save_panel(panel: Panel) -> None:
    ensure(PROCESSED)
    panel.to_frame().to_parquet(panel_path())


def load_panel(cfg: Config, allow_test: bool = False, path: str | None = None) -> Panel:
    """Read the cached panel. Without ``allow_test`` the panel stops at the end of validation."""
    df = pd.read_parquet(path or panel_path())
    panel = Panel.from_frame(df)
    if not allow_test:
        panel = panel.truncate(cfg.periods.validation_end)
    return panel


def check_vault(panel: Panel, cfg: Config, allow_test: bool) -> None:
    """Raise :class:`VaultError` if a validation computation holds test-period rows."""
    if not allow_test and panel.dates[-1] > pd.Timestamp(cfg.periods.validation_end):
        raise VaultError("panel extends into the test period; pass allow_test=True only for the test run")


def big_moves(panel: Panel, threshold: float = 0.25) -> pd.DataFrame:
    """Daily returns above ``threshold`` in absolute value (spec 01 test 9)."""
    rows = []
    for i, t in enumerate(TICKERS):
        hit = np.flatnonzero(np.abs(np.nan_to_num(panel.r[:, i])) > threshold)
        rows += [(t, panel.dates[k].date(), panel.r[k, i]) for k in hit]
    return pd.DataFrame(rows, columns=["ticker", "date", "return"])
