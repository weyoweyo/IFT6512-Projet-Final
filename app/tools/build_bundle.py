"""Build the results bundle ``app/bundle`` from the saved results of the study.

    uv run python app/tools/build_bundle.py [--out app/bundle]

Needs ``results/`` and the prepared data (``data/processed``), so it runs on the author's machine;
its output is committed. It reads the results and never writes them. Nothing is computed on the
test period: what the bundle says about 2020-2026 comes from the files of the single test run.

Every number is copied, or computed by the study's own functions (``spmm.metrics``); the few that
are new (yearly returns, the interval of a Sharpe ratio) are defined in memo 19 §4. The build stops
if one of the checks of :func:`check` fails. No clock is read: the same inputs give the same bytes.

What is left out on purpose, because the site publishes no downloaded market history: the book of each
week, which moves with the market when it is not traded (``market_history.py`` tries to use it; the
bundle holds means over four weeks, rounded to 1% of the NAV); and the gain of a group of instruments
week by week (``progress.md`` §4, P11), given per calendar year.

The inputs of the lab, ``lab/``, come from ``build_store.py``.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import itertools
import json
import math
import re
import shutil
import sys
import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
for folder in (REPO / "app", REPO / "app" / "tools"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import build_store  # noqa: E402
import market_history  # noqa: E402
import privacy  # noqa: E402
from spmm_app.bundle import MANIFEST, SCHEMA, BundleAdapter, canonical  # noqa: E402
from spmm_app.ports import Manifest, PortError  # noqa: E402
from spmm_app.services import statistics as stat  # noqa: E402
from spmm_app.services.books import BLOCK  # noqa: E402

METHODS = ("B1", "B2", "B3", "CC", "SP", "SP-CVaR", "SP-MS")
PERIODS = ("validation", "test")
LAMBDAS = ("0", "0.02", "0.05", "0.1", "0.2")
DISPLAY_BUDGET = 6 * 1024 * 1024  # bytes (memo 19 §1)
HELD = 1e-9  # a smaller position is an empty one, as in spmm.metrics.measures
ACCOUNTS = ("rf_pnl", "pos_pnl", "short_fee", "roll_cost", "trade_spread_fee", "trade_impact")
FEES = ACCOUNTS[2:]

# Experiment tables copied as saved: name in the bundle -> file under results/.
EXPERIMENTS = {
    "exp_kernel": "e0/tickloss.csv",
    "exp_chance": "e1/raw.csv",
    "exp_chance_summary": "e1/summary.csv",
    "exp_sample_size": "e2a/raw.csv",
    "exp_sample_size_summary": "e2a/summary.csv",
    "exp_value": "e2b/raw.csv",
    "exp_value_summary": "e2b/summary.csv",
    "exp_value_size": "e2d/raw.csv",
    "exp_value_size_summary": "e2d/summary.csv",
    "exp_algorithms": "e3a/summary.csv",
    "exp_algorithms_history": "e3a/history.parquet",
    "exp_algorithms_no_cvar": "e3a_lambda0/summary.csv",
    "exp_algorithms_published_rule": "e3a_published_rule/summary.csv",
    "exp_stages": "e3b/summary.csv",
    "exp_trees": "e3c/raw.csv",
    "exp_trees_selected_lambda": "e3c_lam_ms_0.05/raw.csv",
    "exp_draws": "draws/books.csv",
    "exp_draws_trees": "draws/trees.csv",
    "exp_draws_outcomes": "draws/outcomes.csv",
    "exp_draws_sleeves": "draws/sleeves.csv",
}


class BundleError(RuntimeError):
    pass


@dataclass(frozen=True)
class Run:
    """One saved backtest of the full book."""

    id: str
    family: str  # final, lambda, b3 or cc
    method: str
    period: str
    label: str
    parameters: dict
    folder: str  # under results/
    daily: pd.DataFrame
    weekly: pd.DataFrame
    books: dict[str, np.ndarray]
    contrib: np.ndarray
    measures: dict
    measures_file: str

    @property
    def sources(self) -> list[str]:
        files = [f"{self.folder}/{name}" for name in ("daily.parquet", "weekly.parquet", "books.npz")]
        return [f"results/{f}" for f in files] + [f"results/{self.measures_file}"]


@dataclass(frozen=True)
class Item:
    """A file of the bundle before it is written."""

    value: object  # a DataFrame, a dict of arrays, a JSON value, or bytes copied as they are
    sources: list[str]
    test: bool  # holds results of the test period


# ------------------------------------------------------------------------------ the saved runs
def load_runs(repo: Path) -> list[Run]:
    results = repo / "results"
    test = pd.read_csv(results / "e4" / "test.csv").set_index("method")
    runs = []

    def add(run_id: str, family: str, method: str, period: str, label: str, folder: str, **parameters):
        path = results / folder
        if period == "test":
            file = "e4/test.csv"
            measures = {k: v for k, v in test.loc[method].to_dict().items() if not _missing(v)}
        else:
            file = f"{folder}/measures.json"
            measures = json.loads((results / file).read_text(encoding="utf-8"))
        with np.load(path / "books.npz", allow_pickle=False) as z:
            arrays = {name: z[name] for name in z.files}
        contrib = arrays.pop("contrib")
        daily, weekly = pd.read_parquet(path / "daily.parquet"), pd.read_parquet(path / "weekly.parquet")
        runs.append(
            Run(
                run_id,
                family,
                method,
                period,
                label,
                parameters,
                folder,
                daily,
                weekly,
                arrays,
                contrib,
                measures,
                file,
            )
        )

    for period, method in itertools.product(PERIODS, METHODS):
        add(f"final/{method}/{period}", "final", method, period, method, f"e4/{method}_{period}")
    for lam, kind in itertools.product(LAMBDAS, ("recourse", "static")):
        label = f"λ = {lam}, {'with recourse' if kind == 'recourse' else 'without recourse'}"
        method = "SP" if kind == "recourse" else "SP-static"
        add(
            f"lambda/{lam}/{kind}",
            "lambda",
            method,
            "validation",
            label,
            f"e2c/lam{lam}_{kind}",
            lam=float(lam),
            recourse=kind == "recourse",
        )
    for lam in ("2", "5", "10", "20", "50"):
        add(f"b3/{lam}", "b3", "B3", "validation", f"λ_mv = {lam}", f"grids/b3_{lam}", lam_mv=float(lam))
    for eps in ("0.01", "0.05", "0.1"):
        label = f"ε = {100 * float(eps):g}%"
        add(f"cc/{eps}", "cc", "CC", "validation", label, f"grids/cc_{eps}", eps=float(eps))
    return runs


def _missing(value) -> bool:
    return isinstance(value, float) and math.isnan(value)


def always_empty(run: Run) -> bool:
    """The book is empty every week: its excess return is rounding noise, its Sharpe ratio means nothing."""
    return run.measures["empty_share"] == 1.0


def weekly_series(run: Run) -> pd.DataFrame:
    """Return, cash return and wealth of each complete week, from one execution day to the next.

    The same construction as ``scripts/93_report_numbers.py``: it needs the saved run only. The last
    week of validation is not complete (it runs into the test period) and stays empty.
    """
    d, starts = run.daily, pd.DatetimeIndex(run.weekly.exe_date)
    ends = list(starts[1:]) + [d.index[-1] if run.period == "test" else pd.NaT]
    cash = (1 + (d.rf_pnl / d.nav.shift(1)).fillna(0.0)).cumprod()
    grow = lambda s: s.reindex(ends).to_numpy() / s.reindex(starts).to_numpy() - 1
    out = pd.DataFrame({"week_end": pd.DatetimeIndex(ends), "ret": grow(d.nav), "rf": grow(cash)})
    out["excess"] = out.ret - out.rf
    out["wealth"] = (1 + out.ret).cumprod()
    out["cash_wealth"] = (1 + out.rf).cumprod()
    peak = np.maximum.accumulate(np.r_[1.0, out.wealth.dropna().to_numpy()])[1:]
    out["drawdown"] = np.nan
    out.loc[: len(peak) - 1, "drawdown"] = 1 - out.wealth.dropna().to_numpy() / peak
    return out


# ------------------------------------------------------------------------------ tables of the runs
def runs_table(runs: list[Run]) -> pd.DataFrame:
    rows = [
        {
            "run": r.id,
            "family": r.family,
            "method": r.method,
            "period": r.period,
            "label": r.label,
            "recomputable": r.period != "test",
            "always_empty": always_empty(r),
            "lam": r.parameters.get("lam", np.nan),
            "recourse": {True: "with", False: "without"}.get(r.parameters.get("recourse"), ""),
            "lam_mv": r.parameters.get("lam_mv", np.nan),
            "eps": r.parameters.get("eps", np.nan),
        }
        | {k: v for k, v in r.measures.items() if k not in {"method", "period"}}
        for r in runs
    ]
    table = pd.DataFrame(rows)
    return table.astype({c: float for c in table.columns if table[c].dtype == object})


def _key(run: Run, frame: pd.DataFrame) -> pd.DataFrame:
    frame.insert(0, "run", run.id)
    frame.insert(1, "method", run.method)
    frame.insert(2, "period", run.period)
    return frame


def daily_table(finals: list[Run]) -> pd.DataFrame:
    parts = [_key(r, r.daily.reset_index()[["date", "nav", *ACCOUNTS]]) for r in finals]
    return pd.concat(parts, ignore_index=True)


def weekly_table(finals: list[Run]) -> pd.DataFrame:
    parts = []
    for r in finals:
        w = r.weekly.drop(columns="j")
        empty = np.abs(r.books["target"]).sum(axis=1) < HELD
        parts.append(_key(r, pd.concat([w, weekly_series(r)], axis=1).assign(empty=empty)))
    out = pd.concat(parts, ignore_index=True)
    text = {c: out[c].fillna("") for c in ("breach_rows", "m_form", "m_status")}
    return out.assign(**text)


def variants_table(variants: list[Run]) -> pd.DataFrame:
    kept = ["date", "turnover", "cost", "leverage", "capital", "usage_max_target", "breach"]
    parts = []
    for r in variants:
        w = pd.concat([r.weekly[kept], weekly_series(r)[["week_end", "wealth", "cash_wealth"]]], axis=1)
        w["empty"] = np.abs(r.books["target"]).sum(axis=1) < HELD
        parts.append(_key(r, w))
    out = pd.concat(parts, ignore_index=True)
    return out.astype({c: "float32" for c in out.columns if out[c].dtype == "float64"})


def books_arrays(finals: list[Run], groups: dict[str, list[str]], tickers: tuple[str, ...]) -> dict:
    """The books after the trades, as means over ``BLOCK`` weeks in whole hundredths of the NAV.

    ``book``: blocks × instruments. ``exposure``: blocks × asset classes × (long, short). Never the book
    of one week: see ``market_history.py``.
    """
    members = [np.isin(tickers, names) for names in groups.values()]
    out = {}
    for r in finals:
        held = r.books["executed"]
        sides = np.stack(
            [
                np.stack([np.clip(held[:, m], 0, None).sum(axis=1), np.clip(held[:, m], None, 0).sum(axis=1)])
                for m in members
            ]
        )  # classes × sides × weeks
        for name, weekly in (("book", held), ("exposure", np.moveaxis(sides, 2, 0))):
            hundredths = np.rint(100 * market_history.by_blocks(weekly, BLOCK)).astype(np.int16)
            out[f"{r.method}_{r.period}_{name}"] = hundredths
    return out


def attribution_table(finals: list[Run], groups: dict, signals) -> pd.DataFrame:
    """Gain per calendar year by asset class, and by sleeve in validation, as a share of NAV.

    The split by sleeve projects each book on the sleeve portfolios with the study's own function,
    one week at a time; a week counts in the year of its execution day. It needs the signals of the
    period, so for the test only the totals that the test run saved exist (``runs``).
    """
    from spmm.backtest import BacktestResult, BacktestState
    from spmm.metrics import strategy_contributions
    from spmm.universe import IX

    rows = []
    for r in finals:
        days = pd.DataFrame(r.contrib, index=r.daily.index)
        for name, members in groups.items():
            by_year = days[[IX[t] for t in members]].sum(axis=1).groupby(days.index.year).sum()
            rows += [(r.id, r.method, r.period, "asset", name, int(y), float(g)) for y, g in by_year.items()]
        if r.period == "test":
            continue
        whole = BacktestResult(
            r.method, r.period, {}, r.daily, r.contrib, r.weekly, r.books, BacktestState(0.0, np.zeros(30), 0)
        )
        weeks = [
            strategy_contributions(
                replace(whole, weekly=r.weekly.iloc[[w]], books={"target": r.books["target"][[w]]}), signals
            )
            for w in range(len(r.weekly))
        ]
        by_year = pd.DataFrame(weeks).groupby(pd.DatetimeIndex(r.weekly.exe_date).year.to_numpy()).sum()
        rows += [
            (r.id, r.method, r.period, "sleeve", name, int(y), float(g))
            for name in by_year.columns
            for y, g in by_year[name].items()
        ]
    return pd.DataFrame(rows, columns=["run", "method", "period", "kind", "name", "year", "gain"])


def instruments_table(finals: list[Run], tickers: tuple[str, ...]) -> pd.DataFrame:
    parts = []
    for r in finals:
        held = np.abs(r.books["executed"])
        frame = pd.DataFrame(
            {
                "ticker": tickers,
                "gain": r.contrib.sum(axis=0),
                "mean_abs_position": held.mean(axis=0),
                "share_of_weeks_held": (held > HELD).mean(axis=0),
            }
        )
        parts.append(_key(r, frame))
    return pd.concat(parts, ignore_index=True)


def years_table(finals: list[Run]) -> pd.DataFrame:
    """Compounded return per calendar year; the base of the first year is the first close of the run."""
    rows = []
    for r in finals:
        d = r.daily
        cash = (1 + (d.rf_pnl / d.nav.shift(1)).fillna(0.0)).cumprod()
        last_nav, last_cash = d.nav.iloc[0], 1.0
        for year in sorted(set(d.index.year)):
            part = d.index.year == year
            if period_base_only(r, d.index[part]):
                continue  # the close of 31 December 2019 opens the test run; it is not a year
            nav, c = d.nav[part].iloc[-1], cash[part].iloc[-1]
            ret, rf = nav / last_nav - 1, c / last_cash - 1
            rows.append((r.id, r.method, r.period, int(year), ret, rf, ret - rf, d.index[part][-1]))
            last_nav, last_cash = nav, c
    return pd.DataFrame(
        rows, columns=["run", "method", "period", "year", "ret", "cash", "excess", "last_day"]
    )


def period_base_only(run: Run, days: pd.DatetimeIndex) -> bool:
    return len(days) == 1 and days[0] == run.daily.index[0]


# ------------------------------------------------------------------------------ statistics
def trial_dispersion(runs: list[Run]) -> tuple[int, float]:
    """Number of different settings with a book, and the variance of their weekly Sharpe ratios."""
    seen, ratios = set(), []
    for r in runs:
        if r.period == "test" or always_empty(r):
            continue
        e = weekly_series(r).excess.dropna().to_numpy()
        key = hashlib.sha256(np.round(e, 12).tobytes()).hexdigest()  # the finals repeat grid entries
        if key not in seen:
            seen.add(key)
            ratios.append(e.mean() / e.std(ddof=1))
    return len(ratios), float(np.var(ratios, ddof=1))


def sharpe_table(finals: list[Run], trials: int, variance: float) -> pd.DataFrame:
    from spmm.metrics import deflated_sharpe

    rows = []
    for r in finals:
        e = weekly_series(r).excess.dropna().to_numpy()
        s = stat.sharpe_estimate(e)
        rows.append(
            {
                "run": r.id,
                "method": r.method,
                "period": r.period,
                "weeks": s.n,
                "sharpe": s.sharpe,
                "se": s.se,
                "low": s.low,
                "high": s.high,
                "t": s.t,
                "lags": s.lags,
                "skewness": s.skewness,
                "kurtosis": s.kurtosis,
                "se_rule_of_thumb": stat.rule_of_thumb_se(s.n),
                # chance that the ratio beats the best of the study's trials under luck alone;
                # nothing was chosen on the test period, so it has no such number
                "deflated": deflated_sharpe(e, trials, variance) if r.period == "validation" else np.nan,
            }
        )
    return pd.DataFrame(rows)


def pairs_table(finals: list[Run]) -> pd.DataFrame:
    from spmm.metrics import sharpe_difference_test

    rows = []
    for period in PERIODS:
        e = {r.method: weekly_series(r).excess.dropna().to_numpy() for r in finals if r.period == period}
        pairs = list(itertools.combinations(METHODS, 2))
        for a, b in pairs:
            gap, p = sharpe_difference_test(e[a], e[b])
            se = stat.se_of_difference(gap, p)
            rows.append((period, a, b, gap, se, p, stat.corrected_p(p, len(pairs))))
    return pd.DataFrame(rows, columns=["period", "first", "second", "difference", "se", "p", "p_corrected"])


# ------------------------------------------------------------------------------ facts
def universe(repo: Path) -> dict:
    t1 = pd.read_csv(repo / "results/tables/table1_instruments.csv")
    etf = pd.read_csv(repo / "data/static/etf_costs.csv").set_index("ticker")
    fut = pd.read_csv(repo / "data/static/futures.csv").set_index("ticker")
    from spmm.metrics import GROUPS

    group = {t: name for name, members in GROUPS.items() for t in members}
    rows = []
    for row in t1.to_dict("records"):
        t = row["ticker"]
        rows.append(
            {
                "ticker": t,
                "type": row["type"],
                "class": row["class"],
                "group": group[t],
                "currency": row["currency"],
                "sleeves": row["sleeves"].split(),
                "first_date": row["first date"],
                "half_spread_bp": float(etf.half_spread_bp[t]) if t in etf.index else None,
                "margin_ratio": float(fut.margin_ratio[t]) if t in fut.index else None,
                "dollars_per_point": float(fut.dollars_per_point[t]) if t in fut.index else None,
            }
        )
    return {"instruments": rows, "groups": list(GROUPS)}


def limit_names() -> list[str]:
    """Names of the 24 rows of the limit matrices (``spmm.limits.limit_matrices``), in their order."""
    from spmm.universe import CURRENCIES

    nets = ["equity", "Treasury futures", "commodities", *CURRENCIES]
    return ["leverage", "capital", *(f"net {n}, long" for n in nets), *(f"net {n}, short" for n in nets)]


def method_settings(settings) -> dict:
    """The frozen settings that each method uses."""
    used = {
        "B1": (),
        "B2": ("n",),
        "B3": ("lam_mv",),
        "CC": ("n_chance", "eps", "cc_form"),
        "SP": ("n",),
        "SP-CVaR": ("n", "lam", "beta"),
        "SP-MS": ("n", "lam", "beta", "H", "lam_ms", "tree_no", "cap_from_tree"),
    }
    shared = {"b": settings.b, "tau": settings.tau, "theta": settings.theta}
    return {
        "shared": _plain(shared),
        "methods": {m: _plain({k: getattr(settings, k) for k in keys}) for m, keys in used.items()},
    }


def periods(runs: list[Run], cfg) -> dict:
    from spmm.metrics import annual_return

    out = {}
    for period in PERIODS:
        r = next(x for x in runs if x.family == "final" and x.period == period)
        series = weekly_series(r)
        out[period] = {
            "first_decision": _day(r.weekly.date.iloc[0]),
            "last_decision": _day(r.weekly.date.iloc[-1]),
            "first_execution": _day(r.weekly.exe_date.iloc[0]),
            "last_day": _day(r.daily.index[-1]),
            "decisions": len(r.weekly),
            "complete_weeks": int(series.ret.notna().sum()),
            "stress_decisions": int(r.weekly.regime.sum()),
            "cash_annual_return": annual_return(series.rf.dropna().to_numpy()),
            "recomputable": period != "test",
        }
    return {"periods": out, "vix_stress": float(cfg.regime.vix_stress), "fund_nav": float(cfg.fund.nav)}


def ledger(repo: Path, runs: list[Run]) -> dict:
    """The study's trials ledger, counted (``RESEARCH_LOG.md``), and what luck alone would give."""
    from spmm.experiments.common import n_trials

    starts, ends = [], {}
    for line in (repo / "RESEARCH_LOG.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7 or cells[1] not in {"start", "end"}:
            continue
        if cells[1] == "start":
            label = json.loads(cells[4].strip("`")).get("label")
            starts.append(
                {"time": cells[0], "id": cells[2], "method": cells[3], "label": label, "tag": cells[6]}
            )
        else:
            ends[cells[2]] = float(cells[7])
    kinds = Counter(s["tag"] or "full" for s in starts)
    counted = [s for s in starts if s["tag"] != "quick"]
    settings, variance = trial_dispersion(runs)
    return {
        "backtests_logged": len(starts),
        "by_kind": dict(sorted(kinds.items())),
        "trials": n_trials(),
        "settings_with_a_book": settings,
        "weekly_sharpe_variance": variance,
        "best_sharpe_by_luck": stat.best_sharpe_by_luck(n_trials(), variance),
        "first": starts[0]["time"],
        "last": starts[-1]["time"],
        "log": [
            {k: s[k] for k in ("time", "method", "label", "tag")} | {"score": ends.get(s["id"])}
            for s in counted
        ],
    }


# ------------------------------------------------------------------------------ the reference list
ACCENTS = {"'": "\u0301", "`": "\u0300", '"': "\u0308", "^": "\u0302", "~": "\u0303", "c": "\u0327"}
LETTERS = {r"\o": "ø", r"\O": "Ø", r"\l": "ł", r"\ss": "ß", r"\ae": "æ", r"\i": "i"}


def plain_tex(text: str) -> str:
    """The few LaTeX forms that the reference list uses, as plain text."""
    text = re.sub(r"\\url\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\c\{(\w)\}", lambda m: m[1] + ACCENTS["c"], text)
    text = re.sub(r"\\(['`\"^~])\{?(\w)\}?", lambda m: m[2] + ACCENTS[m[1]], text)
    for tex, letter in LETTERS.items():
        text = re.sub(re.escape(tex) + r"(?![A-Za-z])", letter, text)
    text = text.replace("---", "—").replace("--", "–").replace(r"\&", "&").replace("~", " ")
    return " ".join(unicodedata.normalize("NFC", text.replace("{", "").replace("}", "")).split())


def references(text: str) -> dict[str, dict]:
    """The entries of a BibTeX file whose fields are all written as ``name = {value}``."""
    out = {}
    for m in re.finditer(r"^@(\w+)\{([^,\s]+),\s*$(.*?)^\}", text, flags=re.MULTILINE | re.DOTALL):
        kind, key, body = m.groups()
        fields, at = {}, 0
        while found := re.compile(r"(\w+)\s*=\s*\{").search(body, at):
            depth, i = 1, found.end()
            while depth:
                depth += {"{": 1, "}": -1}.get(body[i], 0)
                i += 1
            fields[found[1].lower()] = plain_tex(body[found.end() : i - 1])
            at = i
        out[key] = {"kind": kind.lower()} | fields
    return out


# ------------------------------------------------------------------------------ assembly
def _day(value) -> str:
    return str(pd.Timestamp(value).date())


def _plain(value):
    """Plain JSON types; an infinite number (a switched-off kernel) is written as the text 'inf'."""
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and math.isinf(value):
        return "inf" if value > 0 else "-inf"
    return value


def experiment(path: Path) -> pd.DataFrame:
    frame = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    mixed = [c for c in frame.columns if frame[c].dtype == object]  # True, False or missing
    return frame.assign(**{c: frame[c].map({True: 1.0, False: 0.0}) for c in mixed})


def assemble(repo: Path = REPO, say: Callable[[str], None] = lambda text: None) -> dict[str, Item]:
    """Every file, by its name in the bundle: the display part, then the decision store ``lab/``."""
    from spmm.experiments.common import load_context
    from spmm.metrics import GROUPS
    from spmm.universe import TICKERS

    ctx = load_context()  # the panel and the signals of the study, cut at the end of validation
    runs = load_runs(repo)
    finals = [r for r in runs if r.family == "final"]
    variants = [r for r in runs if r.family != "final"]
    book = ledger(repo, runs)
    of = lambda some: [f for r in some for f in r.sources]
    signals = (
        "data/processed/"
        + sorted(
            p.name
            for p in (repo / "data/processed").glob(f"signals_{ctx.market.panel.dates[-1].date()}_*.npz")
        )[0]
    )
    items = {
        "runs.parquet": Item(runs_table(runs), of(runs), True),
        "daily.parquet": Item(daily_table(finals), of(finals), True),
        "weekly.parquet": Item(weekly_table(finals), of(finals), True),
        "variants_weekly.parquet": Item(variants_table(variants), of(variants), False),
        "books.npz": Item(books_arrays(finals, GROUPS, TICKERS), of(finals), True),
        "attribution.parquet": Item(
            attribution_table(finals, GROUPS, ctx.signals), [*of(finals), signals], True
        ),
        "instruments.parquet": Item(instruments_table(finals, TICKERS), of(finals), True),
        "years.parquet": Item(years_table(finals), of(finals), True),
        "sharpe.parquet": Item(
            sharpe_table(finals, book["trials"], book["weekly_sharpe_variance"]),
            [*of(runs), "RESEARCH_LOG.md"],
            True,
        ),
        "pairs.parquet": Item(pairs_table(finals), of(finals), True),
        "universe.json": Item(
            universe(repo) | {"limits": limit_names()},
            ["results/tables/table1_instruments.csv", "data/static/etf_costs.csv", "data/static/futures.csv"],
            False,
        ),
        "methods.json": Item(method_settings(ctx.settings), ["results/selected.json", "config.yaml"], False),
        "periods.json": Item(periods(runs, ctx.cfg), [*of(finals), "config.yaml"], True),
        "references.json": Item(
            references((repo / "reports/references.bib").read_text(encoding="utf-8")),
            ["reports/references.bib"],
            False,
        ),
        "ledger.json": Item(book, [*of(runs), "RESEARCH_LOG.md"], False),
    }
    for name, file in EXPERIMENTS.items():
        items[f"{name}.parquet"] = Item(experiment(repo / "results" / file), [f"results/{file}"], False)
    for path in sorted((repo / "results" / "tables").glob("*.csv")):
        rel = f"results/tables/{path.name}"
        items[f"tables/{path.name}"] = Item(path.read_bytes(), [rel], path.name == "table8_test.csv")
    say("solving the 24 dates of the lab from cash with every method")
    validation = {r.method: r for r in finals if r.period == "validation"}
    prepared = [signals, "data/processed/panel.parquet", "results/selected.json", "config.yaml"]
    prepared += [f for r in validation.values() for f in r.sources]
    for name, value in build_store.tables(ctx, validation).items():
        items[name] = Item(value, prepared, False)
    return items


def encode(value: object) -> bytes:
    if isinstance(value, bytes):
        return value
    buffer = io.BytesIO()
    if isinstance(value, pd.DataFrame):
        value.to_parquet(buffer, index=False, compression="zstd")
        return buffer.getvalue()
    if value and all(isinstance(v, np.ndarray) for v in value.values()):
        np.savez_compressed(buffer, **value)
        return buffer.getvalue()
    text = json.dumps(_plain(value), indent=1, ensure_ascii=False, allow_nan=False)
    return (text + "\n").encode()


def manifest(items: dict[str, Item], blobs: dict[str, bytes], repo: Path) -> bytes:
    selected = json.loads((repo / "results" / "selected.json").read_text(encoding="utf-8"))
    used = sorted({s for item in items.values() for s in item.sources})
    files = {}
    for name, item in sorted(items.items()):
        table = item.value
        if name.endswith(".csv"):
            table = pd.read_csv(io.BytesIO(blobs[name]))
        is_table = isinstance(table, pd.DataFrame)
        files[name] = {
            "sha256": hashlib.sha256(blobs[name]).hexdigest(),
            "bytes": len(blobs[name]),
            "rows": len(table) if is_table else None,
            "columns": list(table.columns) if is_table else [],
            "recomputable": not item.test,
            "sources": sorted(set(item.sources)),
        }
    return encode(
        {
            "schema": SCHEMA,
            "code_version": selected["code_version"],
            "settings": _plain(selected["settings"]),
            "files": files,
            "sources": {s: hashlib.sha256((repo / s).read_bytes()).hexdigest() for s in used},
        }
    )


# ------------------------------------------------------------------------------ the checks
def check(bundle: BundleAdapter, repo: Path = REPO) -> list[str]:
    """The build checks of memo 19 §1 that need no saved run; each fault is a sentence.

    They read the bundle through the app's own reader, so a file that the app could not read, or a
    hash that differs, fails here first. The tests run them on the committed bundle.
    """
    out = [f"unreadable: {f}" for f in bundle.faults()]
    if out:
        return out
    runs = bundle.table("runs").set_index("run")
    daily, weekly = bundle.table("daily"), bundle.table("weekly")
    periods_ = bundle.facts("periods")["periods"]

    # 1. the accounts add up, to the cent
    for run, d in daily.groupby("run"):
        parts = d[["rf_pnl", "pos_pnl"]].to_numpy().sum() - d[list(FEES)].to_numpy().sum()
        gap = d.nav.iloc[-1] - d.nav.iloc[0] - parts
        if abs(gap) > 0.01:
            out.append(f"{run}: the accounts miss {gap:.4f} dollars of the NAV")
    # 2. the measures are those of the report's tables
    for period in PERIODS:
        printed = bundle.table(f"tables/table8_{period}").set_index("measure")
        for method in METHODS:
            row = runs.loc[f"final/{method}/{period}"]
            for measure, value in printed[method].items():
                if not _same(value, row[measure]):
                    out.append(f"{method}, {period}: {measure} is {row[measure]}, the report has {value}")
    grids = (
        ("lambda", "table6_lambda", "lam"),
        ("b3", "table6_lambda_mv", "lam_mv"),
        ("cc", "table6_eps", "eps"),
    )
    for family, table, setting in grids:
        printed, ours = bundle.table(f"tables/{table}"), runs[runs.family == family].reset_index()
        if "recourse" in printed:
            printed["recourse"] = printed.recourse.map({True: "with", False: "without"})
        keys = [setting] + (["recourse"] if "recourse" in printed else [])
        both = printed.merge(ours, on=keys, suffixes=("", "_ours"))
        if len(both) != len(printed) or len(ours) != len(printed):
            out.append(f"{table}: {len(both)} of {len(printed)} rows found")
        for c in printed.columns.difference(keys):
            if not all(_same(a, b) for a, b in zip(both[c], both[f"{c}_ours"], strict=True)):
                out.append(f"{table}: column {c} differs from the saved runs")
    # 3. the yearly attribution sums to the measures of the run
    att = bundle.table("attribution")
    for (run, kind, name), g in att.groupby(["run", "kind", "name"]).gain.sum().items():
        if abs(g - runs.loc[run, f"{kind}_{name}"]) > 1e-9:
            out.append(f"{run}: the {kind} gain of {name} does not sum to the measure")
    totals = bundle.table("instruments").groupby("run").gain.sum()
    assets = att[att.kind == "asset"].groupby("run").gain.sum()
    if (totals - assets).abs().max() > 1e-9:
        out.append("the gains by instrument and by asset class do not agree")
    # 4. dates inside their period; the lab part has no date after validation
    for frame, column in ((daily, "date"), (weekly, "date"), (weekly, "week_end")):
        for period, g in frame.groupby("period"):
            first, last = periods_[period]["first_decision"], periods_[period]["last_day"]
            if not g[column].dropna().between(first, last).all():
                out.append(f"{period}: {column} outside {first} to {last}")
    if not periods_["validation"]["last_day"] <= "2019-12-31" <= periods_["test"]["first_decision"]:
        out.append("the two periods are not where they should be")
    if bundle.table("variants_weekly").date.max() > pd.Timestamp("2019-12-31"):
        out.append("a variant goes beyond validation")
    # 5. the tests of the report
    pairs = bundle.table("pairs").set_index(["period", "first", "second"])
    quoted = pd.read_csv(repo / "reports/tables/text_numbers.csv").set_index("statement").value
    for period in PERIODS:
        smallest = quoted[f"{period}: smallest p-value of a pair, corrected for the number of pairs"]
        if not _same(smallest, pairs.loc[period].p_corrected.min()):
            out.append(f"{period}: the smallest corrected p-value is not the report's")
        for a, b in [("CC", m) for m in METHODS if m != "CC"] + [("SP", "B2")]:
            sign = 1 if METHODS.index(a) < METHODS.index(b) else -1
            row = pairs.loc[(period, *((a, b) if sign == 1 else (b, a)))]
            text = f"{period}: Sharpe ratio of {a} minus {b}"
            if not (_same(quoted[text], sign * row.difference) and _same(quoted[f"{text}, p-value"], row.p)):
                out.append(f"{text}: not the number of the report")
        if not _same(
            quoted[f"{period}: return of cash per year"], 100 * periods_[period]["cash_annual_return"]
        ):
            out.append(f"{period}: the return of cash is not the report's")
    # 6. the books are means over some weeks, in hundredths of the NAV: never the book of one week
    weeks = weekly.groupby(["method", "period"]).size()
    expected = {f"{m}_{p}_{kind}" for m in METHODS for p in PERIODS for kind in ("book", "exposure")}
    if set(bundle.arrays("books")) != expected:
        out.append("books.npz holds something else than mean books and mean exposures")
    for name, a in bundle.arrays("books").items():
        method, period, _ = name.rsplit("_", 2)
        if a.dtype != np.int16 or len(a) != math.ceil(weeks[method, period] / BLOCK):
            out.append(f"books.npz: {name} is not a mean over {BLOCK} weeks in hundredths of the NAV")
    # 7. the statistics come from the same series as the measures
    s = bundle.table("sharpe").set_index("run")
    for run, w in weekly.groupby("run"):
        for name, value in (("sharpe", s.sharpe[run]), ("max_drawdown", w.drawdown.max())):
            if not _same(runs.loc[run, name], value):
                out.append(
                    f"{run}: {name} of the weekly series is {value}, the measure {runs.loc[run, name]}"
                )
    return out


def check_history(bundle: BundleAdapter) -> list[str]:
    """No market history can be worked back from the books. Needs the prepared data (validation only)."""
    from spmm.config import default_config
    from spmm.data.panel import load_panel

    panel = load_panel(default_config())
    days = panel.dates
    weekly, daily = (bundle.table(n).query("period == 'validation'") for n in ("weekly", "daily"))
    exe = pd.DatetimeIndex(weekly[weekly.method == METHODS[0]].exe_date)
    level = np.cumprod(1 + np.nan_to_num(panel.r), axis=0)[days.get_indexer(exe)]
    navs = [daily[daily.method == m].set_index("date").nav.reindex(exe).to_numpy() for m in METHODS]
    found = market_history.share_found(
        [bundle.arrays("books")[f"{m}_validation_book"] / 100 for m in METHODS],
        [market_history.by_blocks(nav, BLOCK) for nav in navs],
        market_history.by_blocks(level, BLOCK),
    )
    if found > market_history.ALLOWED:
        return [f"the books give away {found:.1%} of the moves of the market"]
    return []


def check_texts(bundle: BundleAdapter) -> list[str]:
    """No personal identifier in a table, a fact or the manifest."""
    texts = {}
    for name in bundle.manifest().files:
        stem = name.rsplit(".", 1)[0]
        if name.endswith((".parquet", ".csv")):
            texts[name] = bundle.table(stem).to_csv()
        elif name.endswith(".json"):
            texts[name] = json.dumps(bundle.facts(stem), ensure_ascii=False)
    texts[MANIFEST] = " ".join(s for f in bundle.manifest().files.values() for s in f.sources)
    return privacy.faults(texts, privacy.private_patterns())


def _same(a, b, tol: float = 1e-8) -> bool:
    """Equal up to the ten digits of the report's files; two missing values are equal."""
    a, b = float(a), float(b)
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return abs(a - b) <= tol * max(1.0, abs(a))


# ------------------------------------------------------------------------------ the build
def fingerprint(paths: list[Path]) -> str:
    """Hash of the names and contents of files, to show that the build changed none of them."""
    h = hashlib.sha256()
    for path in paths:
        h.update(f"{path.name}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode())
    return h.hexdigest()


def protected(repo: Path) -> list[Path]:
    files = [p for p in sorted((repo / "results").rglob("*")) if p.is_file()]
    return [*files, *sorted((repo / "data/processed").glob("*")), repo / "RESEARCH_LOG.md"]


def build(out: Path, repo: Path = REPO, say: Callable[[str], None] = lambda text: None) -> BundleAdapter:
    before = fingerprint(protected(repo))
    say("reading the saved runs")
    items = assemble(repo, say)
    blobs = {name: encode(item.value) for name, item in items.items()}
    for part, budget in (("display", DISPLAY_BUDGET), ("lab", build_store.BUDGET)):
        size = sum(len(b) for name, b in blobs.items() if name.startswith("lab/") == (part == "lab"))
        if size > budget:
            raise BundleError(
                f"the {part} part is {size / 1e6:.2f} MB, over its budget of {budget / 1e6:.2f} MB"
            )

    fresh = out.with_name(out.name + ".new")
    _clear(fresh)
    for name, blob in blobs.items():
        (fresh / name).parent.mkdir(parents=True, exist_ok=True)
        (fresh / name).write_bytes(blob)
    (fresh / MANIFEST).write_bytes(manifest(items, blobs, repo))  # last: it vouches for the others

    say("checking the bundle")
    new = BundleAdapter(fresh)
    faults = check(new, repo) + check_texts(new) + check_history(new)
    if fingerprint(protected(repo)) != before:
        faults.append("the build changed a file of results/, data/processed/ or RESEARCH_LOG.md")
    if faults:
        raise BundleError("\n  ".join([f"{len(faults)} checks failed (files kept in {fresh.name})", *faults]))
    _clear(out)
    fresh.rename(out)
    return BundleAdapter(out)


def _clear(out: Path) -> None:
    """Remove a previous bundle, and nothing else."""
    if not out.exists():
        return
    if any(out.iterdir()) and not (out / "runs.parquet").is_file():
        raise BundleError(f"{out} exists and is not a previous bundle: it is left untouched")
    shutil.rmtree(out)


def changes(old: Manifest | None, new: Manifest) -> list[str]:
    """What a rebuild changed, for a human to read before the commit."""
    if old is None:
        return ["first build"]
    a, b = old.files, new.files
    lines = [f"+ {n}" for n in b if n not in a] + [f"- {n}" for n in a if n not in b]
    lines += [f"~ {n}" for n in b if n in a and a[n].sha256 != b[n].sha256]
    if canonical(dict(old.settings)) != canonical(dict(new.settings)):
        lines.append("~ the frozen settings")
    return lines or ["nothing changed"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=REPO / "app" / "bundle")
    args = parser.parse_args(argv)
    old, unread = None, ""
    if (args.out / MANIFEST).is_file():  # read now: the folder is replaced below
        try:
            old = BundleAdapter(args.out).manifest()
        except PortError as exc:
            unread = f"it could not be read: {exc}"
    try:
        new = build(args.out, say=print)
    except (BundleError, PortError, OSError) as exc:
        print(f"bundle not built: {exc}", file=sys.stderr)
        return 1
    m = new.manifest()
    size = sum(f.bytes for f in m.files.values())
    print(f"bundle written to {args.out}: {len(m.files)} files, {size / 1e6:.2f} MB, manifest {m.hash}")
    print(f"code version {m.code_version}, settings {m.settings_hash}; all checks pass")
    print("compared with the previous bundle:", *([unread] if unread else changes(old, m)), sep="\n  ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
