"""Tables of the final report (spec 17), built from ``results/`` only (spec 16 test 5).

Each function reads the raw results of one experiment and writes ``results/tables/<name>.csv``
and ``<name>.tex`` (booktabs). A table whose inputs are missing is skipped.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from spmm.data.calendar import VALIDATION
from spmm.paths import RESULTS, TABLES, ensure
from spmm.universe import CLASS_COMMODITY, CLASS_EQUITY, CURRENCY_OF, ETFS, SLEEVES, TICKERS, UNIVERSE

log = logging.getLogger(__name__)


def to_latex(df: pd.DataFrame, caption: str, label: str, digits: int = 3) -> str:
    """A booktabs table without extra dependencies."""

    def fmt(v):
        if isinstance(v, (float, np.floating)):
            return "--" if not np.isfinite(v) else f"{v:.{digits}f}"
        return str(v).replace("_", r"\_").replace("%", r"\%").replace("&", r"\&")

    cols = [fmt(c) for c in df.columns]
    lines = [
        r"\begin{table}[ht]",
        r"\centering",
        r"\small",
        r"\begin{tabular}{" + "l" * 1 + "r" * (len(cols) - 1) + "}",
        r"\toprule",
        " & ".join(cols) + r" \\",
        r"\midrule",
    ]
    lines += [" & ".join(fmt(v) for v in row) + r" \\" for row in df.itertuples(index=False)]
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        rf"\caption{{{caption}}}",
        rf"\label{{{label}}}",
        r"\end{table}",
    ]
    return "\n".join(lines) + "\n"


def write(df: pd.DataFrame, name: str, caption: str, digits: int = 3, out: Path | None = None) -> Path:
    out = ensure(out or TABLES)
    df.to_csv(out / f"{name}.csv", index=False)
    (out / f"{name}.tex").write_text(to_latex(df, caption, f"tab:{name}", digits))
    return out / f"{name}.csv"


def _read(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        log.warning("missing %s: table skipped", path)
        return None
    return pd.read_csv(path)


# ----------------------------------------------------------------------------- Table 1 and 2
def table1_instruments(market, out: Path | None = None) -> pd.DataFrame:
    first = market.panel.first_pos()
    rows = []
    for i, t in enumerate(TICKERS):
        cls = "equity" if t in CLASS_EQUITY else "commodity" if t in CLASS_COMMODITY else "Treasury"
        rows.append(
            {
                "ticker": t,
                "type": "ETF" if t in ETFS else "future",
                "class": cls,
                "currency": CURRENCY_OF.get(t, "USD"),
                "sleeves": " ".join(k for k in SLEEVES if t in UNIVERSE[k]),
                "first date": str(market.panel.dates[first[i]].date()) if first[i] >= 0 else "--",
                "source": "Yahoo Finance",
            }
        )
    df = pd.DataFrame(rows)
    write(df, "table1_instruments", "The 30 instruments.", out=out)
    return df


def table2_sleeves(market, signals, out: Path | None = None) -> pd.DataFrame:
    cal = market.cal
    j0 = cal.first_on_or_after(market.cfg.periods.first_ic_week)
    jv = cal.first_on_or_after(market.cfg.periods.validation_start)
    val = cal.weeks(VALIDATION)
    rows = []
    for name, idx in (("2008-06 to 2012", np.arange(j0, jv - 1)), ("2013-2019", val)):
        Rg, Rex = signals.Rg[idx], signals.Rex[idx]
        ok = np.isfinite(Rg).all(axis=1)
        for k, s in enumerate(SLEEVES):
            g, n = Rg[ok, k], Rex[ok, k]
            rows.append(
                {
                    "period": name,
                    "sleeve": s,
                    "gross Sharpe": np.sqrt(52) * g.mean() / g.std(ddof=1),
                    "net Sharpe": np.sqrt(52) * n.mean() / n.std(ddof=1),
                    "cost bp/yr": 1e4 * 52 * float(np.nanmean(signals.Kc[idx, k])),
                    "gamma median": float(np.median(signals.gamma[idx, k])),
                    "IC end": float(signals.IC[idx[-1], k]),
                }
            )
    df = pd.DataFrame(rows)
    write(df, "table2_sleeves", "The five sleeves at 10\\% volatility, weekly.", out=out)
    return df


# ----------------------------------------------------------------------------- experiment tables
def table3_chance(root: Path = RESULTS, out: Path | None = None):
    df = _read(root / "e1" / "summary.csv")
    if df is not None:
        write(df, "table3_chance", "Chance constraint on the 24 dates (E1).", 4, out)
    return df


def table4_saa(root: Path = RESULTS, out: Path | None = None):
    df = _read(root / "e2a" / "summary.csv")
    if df is not None:
        write(df, "table4_saa", "Sample size of the two-stage model (E2a), bp of NAV.", 3, out)
    return df


def table5_vss(root: Path = RESULTS, out: Path | None = None):
    b = _read(root / "e2b" / "summary.csv")
    d = _read(root / "e2d" / "summary.csv")
    if b is not None:
        write(b, "table5_vss", "VSS and EVPI along the SP validation run (E2b), bp of NAV.", 3, out)
    if d is not None:
        write(d, "table5b_vss_size", "VSS and EVPI against fund size (E2d), bp of NAV.", 3, out)
    return b, d


def table6_selection(root: Path = RESULTS, out: Path | None = None):
    parts = []
    for path, cols, setting in (
        (root / "e0" / "tickloss.csv", ["b", "tau", "loss", "hit_rate", "median_ess"], "b, tau"),
        (
            root / "e2c" / "summary.csv",
            ["lam", "recourse", "S", "sharpe", "volatility", "cvar95", "turnover", "empty_share"],
            "lambda",
        ),
        (root / "grids" / "b3.csv", ["lam_mv", "S", "sharpe", "volatility"], "lambda_mv"),
        (root / "grids" / "cc.csv", ["eps", "S", "sharpe", "volatility", "cc_breach_rate"], "eps"),
        (root / "e3b" / "summary.csv", ["H", "lam_ms", "S", "volatility", "cash_share"], "H"),
    ):
        df = _read(path)
        if df is not None:
            sub = df[[c for c in cols if c in df.columns]].copy()
            write(
                sub,
                f"table6_{setting.replace(', ', '_')}",
                f"Validation results for the choice of {setting}.",
                4,
                out,
            )
            parts.append(sub)
    return parts


def table7_algorithms(root: Path = RESULTS, out: Path | None = None):
    df = _read(root / "e3a" / "summary.csv")
    if df is not None:
        cols = ["date", "paths", "method", "iterations", "time", "value", "gap_bp", "gap_pct", "status"]
        write(
            df[[c for c in cols if c in df.columns]],
            "table7_algorithms",
            "Extensive form, progressive hedging and SDDP (E3a), bp of W0.",
            4,
            out,
        )
    return df


MEASURE_ROWS = [
    "net_annual_return",
    "volatility",
    "sharpe",
    "sortino",
    "max_drawdown",
    "drawdown_weeks",
    "calmar",
    "cvar95",
    "worst_week",
    "skewness",
    "S",
    "turnover",
    "cost_spread_fee_bp",
    "cost_impact_bp",
    "cost_short_fee_bp",
    "cost_roll_bp",
    "leverage_mean",
    "leverage_max",
    "capital_mean",
    "capital_max",
    "forced_weeks",
    "breach_freq",
    "breach_sev_max",
    "cc_breach_rate",
    "sp500_beta",
    "sp500_corr",
    "calm_sharpe",
    "stress_sharpe",
    "return_2020",
    "mdd_2020",
    "return_2022",
    "mdd_2022",
    "var_exceed_share",
]


def table8_comparison(root: Path = RESULTS, out: Path | None = None) -> dict:
    res = {}
    for period in ("validation", "test"):
        df = _read(root / "e4" / f"{period}.csv")
        if df is None:
            continue
        rows = [r for r in MEASURE_ROWS if r in df.columns]
        t = df.set_index("method")[rows].T.reset_index().rename(columns={"index": "measure"})
        write(t, f"table8_{period}", f"Final comparison, {period} period (E4).", 3, out)
        res[period] = t
    return res


def build_all(market=None, signals=None, root: Path = RESULTS, out: Path | None = None) -> None:
    if market is not None:
        table1_instruments(market, out)
        if signals is not None:
            table2_sleeves(market, signals, out)
    table3_chance(root, out)
    table4_saa(root, out)
    table5_vss(root, out)
    table6_selection(root, out)
    table7_algorithms(root, out)
    table8_comparison(root, out)
