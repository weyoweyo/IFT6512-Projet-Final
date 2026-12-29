"""Selection (30_select), E4 final comparison and E5 robustness (spec 15).

The test period is touched once: ``run_test`` needs ``unlock=True``, a frozen
``results/selected.json`` and the same code version as the one recorded when it was
frozen; it refuses to run twice unless ``force`` is given.
"""

from __future__ import annotations

import datetime as dt
import json

import pandas as pd

from spmm.backtest import BacktestResult
from spmm.backtest import run as run_backtest
from spmm.data.calendar import TEST, VALIDATION
from spmm.experiments.common import (
    Context,
    code_version,
    load_context,
    out_dir,
    pmap,
    read_selected,
    validation_run,
)
from spmm.methods import METHODS, make
from spmm.metrics import measures
from spmm.paths import SELECTED, ensure


def freeze() -> dict:
    """30_select: freeze every selected value with the code version (before the test run)."""
    sel = read_selected()
    if not sel.get("settings"):
        raise RuntimeError("nothing selected yet: run E0, E2a, E1, E2c, the grids and E3b first")
    sel["frozen"] = True
    sel["code_version"] = code_version()
    sel["frozen_at"] = dt.datetime.now(dt.UTC).isoformat()
    ensure(SELECTED.parent)
    SELECTED.write_text(json.dumps(sel, indent=1, default=float))
    return sel


def _validation(ctx: Context, name: str) -> dict:
    path = ctx.out(f"e4/{name}_validation")
    res = validation_run(ctx, make(name), label=f"e4-{name}", save_to=path)
    return {"method": name} | measures(res, ctx.market, ctx.signals)


def run_validation(ctx: Context, methods: tuple[str, ...] = METHODS) -> pd.DataFrame:
    table = pd.DataFrame(pmap(_validation, list(methods), ctx))
    table.to_csv(ctx.out("e4") / "validation.csv", index=False)
    return table


def _check_frozen(force: bool) -> dict:
    sel = read_selected()
    if not sel.get("frozen"):
        raise RuntimeError("results/selected.json is missing or not frozen: run scripts/30_select.py")
    if sel.get("code_version") != code_version() and not force:
        raise RuntimeError("the code changed after the settings were frozen (code version differs)")
    if sel.get("test_run_done") and not force:
        raise RuntimeError("the test run has already been done once")
    return sel


def _test(ctx: Context, name: str) -> dict:
    vpath = out_dir(f"e4/{name}_validation")
    state = BacktestResult.load(vpath).state
    res = run_backtest(ctx.engine(), make(name), TEST, state=state)
    res.save(out_dir(f"e4/{name}_test"))
    return {"method": name} | measures(res, ctx.market, ctx.signals)


def run_test(unlock: bool = False, force: bool = False, methods: tuple[str, ...] = METHODS) -> pd.DataFrame:
    if not unlock:
        raise RuntimeError("the test period is locked: pass unlock=True (scripts/40_e4.py --unlock-test)")
    sel = _check_frozen(force)
    for name in methods:
        v = BacktestResult.load(out_dir(f"e4/{name}_validation"))
        if v.params.get("max_weeks") is not None:
            raise RuntimeError(f"the validation run of {name} is a quick run; rerun E4 validation in full")
    ctx = load_context(allow_test=True)  # settings: config defaults replaced by selected.json
    table = pd.DataFrame(pmap(_test, list(methods), ctx))
    table.to_csv(out_dir("e4") / "test.csv", index=False)
    sel["test_run_done"] = dt.datetime.now(dt.UTC).isoformat()
    SELECTED.write_text(json.dumps(sel, indent=1, default=float))
    return table


E5_VARIANTS = {
    "nav_1bn": lambda cfg: {"fund": {"nav": float(cfg.experiments.e5_nav)}},
    "long_margin_50": lambda cfg: {"limits": {"long_etf_margin": 0.5}},
    "no_risk_cap": lambda cfg: {"liquidity": {"risk_cap_enabled": False}},
    "futures_margin_x2": lambda cfg: {"limits": {"futures_margin_multiplier": 2.0}},
    "costs_x2": lambda cfg: {"costs": {"cost_multiplier": 2.0}},
}


def run_e5(
    base: Context, periods: tuple[str, ...] = (VALIDATION,), methods=("B1", "SP-CVaR")
) -> pd.DataFrame:
    """Sensitivity runs with frozen settings; never used for selection (spec 15 E5)."""
    rows = []
    variants = dict(E5_VARIANTS)
    variants["kernel_off"] = None
    for vname, fn in variants.items():
        cfg = base.cfg.override(**fn(base.cfg)) if fn else base.cfg
        st = base.settings.with_(b=float("inf"), tau=float("inf")) if vname == "kernel_off" else base.settings
        for period in periods:
            ctx = load_context(allow_test=period == TEST, cfg=cfg, quick=base.quick, settings=st)
            for name in methods:
                if period == VALIDATION:
                    res = validation_run(
                        ctx,
                        make(name),
                        label=f"e5-{vname}-{name}",
                        save_to=ctx.out(f"e5/{vname}_{name}_validation"),
                    )
                else:
                    if not read_selected().get("test_run_done"):
                        raise RuntimeError("E5 on the test period runs only after the official E4 test run")
                    v = run_backtest(ctx.engine(), make(name), VALIDATION)
                    res = run_backtest(ctx.engine(), make(name), TEST, state=v.state)
                    res.save(out_dir(f"e5/{vname}_{name}_test"))
                rows.append(
                    {"variant": vname, "method": name, "period": period}
                    | measures(res, ctx.market, ctx.signals)
                )
    table = pd.DataFrame(rows)
    table.to_csv(base.out("e5") / "summary.csv", index=False)
    return table
