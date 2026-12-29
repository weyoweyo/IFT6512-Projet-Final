"""One new folder per run of the notebook, so that a run never overwrites ``results/``.

``start()`` creates ``runs/<date>_<time>/`` and sends every output of the package there: raw
results, tables, figures, ``selected.json`` and the ledger ``RESEARCH_LOG.md``. The package keeps
its output paths in ``spmm.paths``; this module changes them from outside, in this process and in
every worker process. ``src/`` is not edited, because ``results/selected.json`` records its hash
(the code version of the single test run).

The submitted ``results/`` folder is only ever read here: to compare a run with it.
"""

from __future__ import annotations

import datetime as dt
import json
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

import spmm.paths as paths

RUNS = paths.ROOT / "runs"
SUBMITTED = paths.ROOT / "results"
PACKAGES = ("numpy", "pandas", "scipy", "highspy", "clarabel", "matplotlib")


# ----------------------------------------------------------------------------- redirection
def redirect(folder: Path) -> None:
    """Point every output path of ``spmm`` to ``folder``, in modules already imported as well."""
    new = {
        "RESULTS": folder,
        "TABLES": folder / "tables",
        "FIGURES": folder / "figures",
        "SELECTED": folder / "selected.json",
        "RESEARCH_LOG": folder / "RESEARCH_LOG.md",
    }
    modules = [m for name, m in list(sys.modules.items()) if name == "spmm" or name.startswith("spmm.")]
    for module in modules:
        for name, value in new.items():
            if hasattr(module, name):
                setattr(module, name, value)


def _init_worker(folder: str, initargs: tuple) -> None:
    """Start of a worker process: redirect its paths too, then the package's own initializer."""
    redirect(Path(folder))
    from spmm.experiments import common

    common._init_worker(*initargs)


class _Pool(ProcessPoolExecutor):
    """The pool of ``common.pmap``, whose workers write to the same run folder."""

    def __init__(self, max_workers=None, initializer=None, initargs=()):
        super().__init__(max_workers, initializer=_init_worker, initargs=(str(paths.RESULTS), initargs))


def start(mode: str, name: str | None = None) -> Path:
    """Create ``runs/<date>_<time>/`` (or reopen the run called ``name``) and redirect to it."""
    if mode not in ("quick", "full", "report"):
        raise ValueError(f"MODE is 'quick', 'full' or 'report', not {mode!r}")
    from spmm.experiments import common

    if name:
        folder = RUNS / name
        info = folder / "run_info.json"
        if not info.exists():
            raise FileNotFoundError(f"no run called {name!r} in {RUNS}")
        saved = json.loads(info.read_text())
        if saved["mode"] != mode:
            raise ValueError(f"run {name} was started with MODE = {saved['mode']!r}")
        if saved["code_version"] != (now := common.code_version()):  # its finished steps are from other code
            raise ValueError(f"run {name} was made with code version {saved['code_version']}, not {now}")
    else:
        folder = RUNS / dt.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        folder.mkdir(parents=True)  # fails rather than reuse an existing folder
    redirect(folder)
    common.ProcessPoolExecutor = _Pool
    if not name:
        submitted = json.loads((SUBMITTED / "selected.json").read_text())
        info = {
            "mode": mode,
            "started": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "code_version": common.code_version(),
            "code_version_submitted": submitted["code_version"],
            "python": platform.python_version(),
            "machine": f"{platform.system()} {platform.machine()}",
            "packages": {p: version(p) for p in PACKAGES},
        }
        (folder / "run_info.json").write_text(json.dumps(info, indent=1))
        if mode == "quick":  # a quick run selects nothing: it uses the submitted settings
            (folder / "selected.json").write_text(json.dumps(submitted, indent=1))
    return folder


# ----------------------------------------------------------------------------- steps
def step(ctx, name: str, *functions) -> None:
    """Run the functions of one step with the settings selected so far, once per run folder.

    The settings are read again from ``selected.json`` before each step, as each script does:
    an experiment must see the values chosen by the experiments before it.
    """
    from spmm.experiments import common

    record = paths.RESULTS / "steps.json"
    done = json.loads(record.read_text()) if record.exists() else {}
    if name in done:
        print(f"{name}: already done in this run ({done[name] / 60:.1f} min)")
        return
    ctx.settings = common.current_settings(ctx.cfg)
    t0 = time.perf_counter()
    for fn in functions:
        fn(ctx)
    done[name] = round(time.perf_counter() - t0, 1)
    record.write_text(json.dumps(done, indent=1))
    print(f"{name}: done in {done[name] / 60:.1f} min")


def replay_test(ctx) -> None:
    """Freeze this run's settings and replay the test run (2020-2026) in the run folder.

    The test period was judged with one set of settings, the submitted ones. It is replayed only if
    the code is the submitted version and this run selected exactly the same settings: anything else
    would be a second look at the test.
    """
    from spmm.experiments import common, e4

    submitted = json.loads((SUBMITTED / "selected.json").read_text())["code_version"]
    if (version_now := common.code_version()) != submitted:
        print(f"test period not run: code version {version_now}, submitted version {submitted}")
        return
    settings = compare_settings(paths.RESULTS)
    if not settings["same"].all():
        print("test period not run: this run selected other settings than the submitted ones")
        print(settings[~settings["same"]])
        return
    if not common.read_selected().get("frozen"):
        e4.freeze()
    step(ctx, "E4 test", lambda _: e4.run_test(unlock=True))


# ----------------------------------------------------------------------------- comparison
def compare_settings(root: Path) -> pd.DataFrame:
    """Settings selected by this run beside those of the submitted run."""
    mine = json.loads((root / "selected.json").read_text())["settings"]
    ref = json.loads((SUBMITTED / "selected.json").read_text())["settings"]
    rows = [(k, v, mine.get(k), mine.get(k) == v) for k, v in ref.items()]
    return pd.DataFrame(rows, columns=["setting", "submitted", "this run", "same"]).set_index("setting")


def compare_tables(folder: Path) -> pd.DataFrame:
    """Every CSV table of this run against the submitted one; solve times are left out.

    A number counts as different when it differs by more than one millionth of its own size (and by
    more than 1e-9: rounding noise around zero is not counted). Each cell is judged alone, because a
    table can mix large and small numbers in one column.
    """
    rows = []
    for ref_path in sorted((SUBMITTED / "tables").glob("*.csv")):
        row = {"table": ref_path.stem, "numbers": 0, "different": 0, "largest difference": 0.0, "result": ""}
        rows.append(row)
        if not (folder / ref_path.name).exists():
            row["result"] = "not computed in this run"
            continue
        ref, new = pd.read_csv(ref_path), pd.read_csv(folder / ref_path.name)
        if list(ref.columns) != list(new.columns) or len(ref) != len(new):
            row["result"] = "different rows or columns"
            continue
        same_text = True
        for col in [c for c in ref.columns if not c.startswith("time")]:
            if pd.api.types.is_numeric_dtype(ref[col]) and pd.api.types.is_numeric_dtype(new[col]):
                a, b = ref[col].to_numpy(float), new[col].to_numpy(float)
                # two empty cells match, and so do two infinite values; one empty cell is a difference
                same = np.isclose(a, b, rtol=1e-6, atol=1e-9, equal_nan=True)
                with np.errstate(invalid="ignore"):
                    gap = np.abs(a - b)[~same]
                row["numbers"] += len(ref)
                row["different"] += int((~same).sum())
                row["largest difference"] = max(row["largest difference"], float(np.nanmax([0.0, *gap])))
            else:
                same_text &= bool((ref[col].astype(str) == new[col].astype(str)).all())
        row["result"] = "same" if same_text and row["different"] == 0 else "DIFFERENT"
    return pd.DataFrame(rows).set_index("table")
