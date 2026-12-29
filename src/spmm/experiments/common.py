"""Shared pieces of the experiments (spec 15 §1): context, the 24 dates, the trials ledger,
the frozen settings file and a process pool for independent dates or backtests."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from spmm import backtest as bt
from spmm.config import Config, default_config
from spmm.data.calendar import VALIDATION
from spmm.market import Market
from spmm.methods import Engine, Settings
from spmm.paths import RESEARCH_LOG, RESULTS, ROOT, SELECTED, ensure
from spmm.signals import Signals

log = logging.getLogger(__name__)


# ----------------------------------------------------------------------------- context
@dataclass
class Context:
    market: Market
    signals: Signals
    cfg: Config
    settings: Settings
    quick: bool = False

    def engine(self, settings: Settings | None = None) -> Engine:
        return Engine(self.market, self.signals, settings or self.settings)

    def j_of(self, day) -> int:
        return self.market.cal.index_of(day)

    def out(self, name: str) -> Path:
        """results/<name>, or results/quick/<name> for a smoke run."""
        return out_dir(f"quick/{name}" if self.quick else name)


def load_context(
    allow_test: bool = False, cfg: Config | None = None, quick: bool = False, settings: Settings | None = None
) -> Context:
    cfg = cfg or default_config()
    market = Market.load(cfg, allow_test=allow_test)
    signals = Signals.load_or_build(market)
    return Context(market, signals, cfg, settings or current_settings(cfg), quick)


def out_dir(name: str) -> Path:
    return ensure(RESULTS / name)


# ----------------------------------------------------------------------------- the 24 dates
def the_24_dates(market: Market, cfg: Config) -> pd.DataFrame:
    """Calm: first decision day on or after 1 January and 1 July of each calm year.
    Stress: the 12 highest-VIX decision days traded in validation (spec 15 §1, D16)."""
    cal = market.cal
    y0, y1 = cfg.experiments.calm_years
    rows = []
    for y in range(int(y0), int(y1) + 1):
        for md in ("01-01", "07-01"):
            j = cal.first_on_or_after(f"{y}-{md}")
            rows.append({"date": cal.decision[j], "kind": "calm"})
    val = cal.traded(VALIDATION)
    vix = market.panel.vix[cal.dec_pos[val]]
    top = val[np.argsort(-vix, kind="stable")[: int(cfg.experiments.n_stress_dates)]]
    rows += [{"date": cal.decision[j], "kind": "stress"} for j in sorted(top)]
    out = pd.DataFrame(rows)
    out["j"] = [cal.index_of(d) for d in out.date]
    out["vix"] = market.panel.vix[cal.dec_pos[out.j]]
    return out


# ----------------------------------------------------------------------------- code version and ledger
def code_version() -> str:
    """SHA-256 (first 12 hex) of every source file and the config: changes whenever the code does."""
    h = hashlib.sha256()
    files = sorted((ROOT / "src").rglob("*.py")) + [ROOT / "config.yaml"]
    for f in files:
        h.update(f.relative_to(ROOT).as_posix().encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


def _ledger_lines() -> list[str]:
    return RESEARCH_LOG.read_text(encoding="utf-8").splitlines() if RESEARCH_LOG.exists() else []


def open_trial(method: str, params: dict, tag: str = "") -> str:
    """Append the line of a validation backtest before it starts (spec 15 §1). Returns its id."""
    if not RESEARCH_LOG.exists():
        RESEARCH_LOG.write_text(
            "# Research log (append-only trials ledger, spec 15)\n\n"
            "One `start` line is written before each validation backtest and one `end` line with its\n"
            "score after it. Nothing is ever deleted. Tag `quick` marks smoke runs on a few weeks.\n\n"
            "| time (UTC) | event | trial | method | parameters | code | tag | score S |\n"
            "|---|---|---|---|---|---|---|---|\n",
            encoding="utf-8",
        )
    now = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M:%S")
    blob = json.dumps(params, sort_keys=True, default=str)
    tid = hashlib.sha256(f"{now}|{method}|{blob}|{os.getpid()}".encode()).hexdigest()[:10]
    with RESEARCH_LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"| {now} | start | {tid} | {method} | `{blob}` | {code_version()} | {tag} | |\n")
    return tid


def close_trial(tid: str, method: str, S: float, tag: str = "") -> None:
    now = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M:%S")
    with RESEARCH_LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"| {now} | end | {tid} | {method} | | {code_version()} | {tag} | {S:.6g} |\n")


def ledger_has(tid: str) -> bool:
    return any(f"| start | {tid} |" in line for line in _ledger_lines())


def n_trials() -> int:
    return sum("| start |" in line and "| quick |" not in line for line in _ledger_lines())


def validation_run(
    ctx: Context,
    method,
    settings: Settings | None = None,
    label: str | None = None,
    save_to: Path | None = None,
    max_weeks: int | None = None,
) -> bt.BacktestResult:
    """A logged validation backtest: ledger line, run, score line, saved result."""
    from spmm.metrics import measures

    eng = ctx.engine(settings)
    max_weeks = max_weeks if max_weeks is not None else (26 if ctx.quick else None)
    params = asdict(eng.settings) | {"method": method.name, "label": label, "max_weeks": max_weeks}
    tag = "quick" if ctx.quick else ""
    tid = open_trial(method.name, params, tag)

    def check():
        if not ledger_has(tid):
            raise RuntimeError("a validation backtest must have its line in RESEARCH_LOG.md first")

    res = bt.run(eng, method, VALIDATION, max_weeks=max_weeks, params=params, check_ledger=check)
    meas = measures(res, ctx.market, ctx.signals)
    close_trial(tid, method.name, meas["S"], tag)
    if save_to is not None:
        res.save(save_to)
        (save_to / "measures.json").write_text(json.dumps(meas, indent=1, default=float))
    return res


# ----------------------------------------------------------------------------- frozen settings
def read_selected() -> dict:
    return json.loads(SELECTED.read_text()) if SELECTED.exists() else {}


def current_settings(cfg: Config) -> Settings:
    """Defaults from config.yaml, replaced by every value already selected on validation."""
    st = Settings.defaults(cfg)
    sel = read_selected().get("settings", {})
    keep = {k: v for k, v in sel.items() if k in Settings.__dataclass_fields__}
    return st.with_(**keep) if keep else st


def update_selected(**values) -> dict:
    """Record values selected by an experiment (before the test run only)."""
    sel = read_selected()
    if sel.get("frozen"):
        raise RuntimeError("results/selected.json is frozen; the test run has been prepared")
    sel.setdefault("settings", {}).update(values)
    sel.setdefault("history", []).append({"time": dt.datetime.now(dt.UTC).isoformat(), **values})
    ensure(SELECTED.parent)
    SELECTED.write_text(json.dumps(sel, indent=1, default=float))
    return sel


# ----------------------------------------------------------------------------- processes
_CTX: Context | None = None


def _init_worker(allow_test: bool, quick: bool, settings: dict | None) -> None:
    global _CTX
    logging.basicConfig(level=logging.WARNING)
    cfg = default_config()
    st = Settings(**settings) if settings else None
    _CTX = load_context(allow_test=allow_test, cfg=cfg, quick=quick, settings=st)


def worker_context() -> Context:
    if _CTX is None:
        raise RuntimeError("not inside a worker process")
    return _CTX


def pmap(fn, items: list, ctx: Context, processes: int | None = None) -> list:
    """Map ``fn(ctx, item)`` over items, in worker processes when more than one is asked for."""
    n = int(processes if processes is not None else ctx.cfg.experiments.processes)
    if n <= 1 or len(items) <= 1:
        return [fn(ctx, it) for it in items]
    with ProcessPoolExecutor(
        max_workers=min(n, len(items)),
        initializer=_init_worker,
        initargs=(ctx.market.allow_test, ctx.quick, asdict(ctx.settings)),
    ) as ex:
        return list(ex.map(_call, [(fn, it) for it in items]))


def _call(arg):
    fn, it = arg
    return fn(worker_context(), it)
