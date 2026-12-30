"""The rules that keep one code base for a laptop and a browser, and the layers apart (memo 21 §2).

Checked on the syntax tree of every module of ``spmm_app`` and of the entry point, so a rule
cannot be broken by a comment or kept by a string. The second half plants faults in small
pieces of code and checks that each one is caught: a checker that never fails proves nothing.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
APP = REPO / "app"
MODULES = sorted((APP / "spmm_app").rglob("*.py")) + [APP / "streamlit_app.py"]

# What the browser runtime cannot do, and what a static site must not do.
NO_IMPORT = ("threading", "multiprocessing", "concurrent", "subprocess", "socket", "asyncio")
NO_NETWORK = ("requests", "urllib", "http", "httpx", "aiohttp", "ftplib", "smtplib", "yfinance")
WRITERS = {
    "write_text",
    "write_bytes",
    "mkdir",
    "makedirs",
    "unlink",
    "rmdir",
    "rmtree",
    "rename",
    "touch",
    "to_parquet",
    "to_pickle",
    "to_feather",
    "savez",
    "savez_compressed",
    "savetxt",
    "dump",  # json.dump and pickle.dump write to a file; dumps returns a string
}
WRITERS_WITH_TARGET = {"to_csv", "to_json", "save"}  # they return the text when given no target

# Imports go down only: views -> services -> ports <- adapters. wiring alone names an adapter.
ADAPTERS = ("spmm_app.engine", "spmm_app.bundle")
DRAWING = ("spmm_app.views", "spmm_app.charts")
DRAWS = {"views", "charts", "streamlit_app"}  # the only layers that import streamlit
FOUNDATIONS = {"ports", "paths", "content"}  # they import nothing else of the app
BANNED = {
    "views": ADAPTERS,
    "charts": ADAPTERS,
    "streamlit_app": ADAPTERS,
    "services": (*ADAPTERS, *DRAWING, "spmm_app.wiring"),
    "engine": (*DRAWING, "spmm_app.services", "spmm_app.wiring", "spmm_app.bundle"),
    "bundle": (*DRAWING, "spmm_app.services", "spmm_app.wiring", "spmm_app.engine"),
    "runtime": (*ADAPTERS, *DRAWING, "spmm_app.services", "spmm_app.wiring"),
}


def name_of(path: Path) -> str:
    """Dotted module name: spmm_app.views.about, or streamlit_app for the entry point."""
    parts = list(path.relative_to(APP).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def layer(module: str) -> str:
    parts = module.split(".")
    return parts[1] if len(parts) > 1 else parts[0]  # views, services, engine, ... or streamlit_app


def imports_of(source: str, module: str, is_package: bool = False) -> set[str]:
    """Every module that a piece of code imports, at any depth, as absolute dotted names.

    ``from ..ports import X`` gives ``spmm_app.ports`` and ``spmm_app.ports.X`` (X may be a
    module); a rule matches a name or any name below it.
    """
    package = module.split(".") if is_package else module.split(".")[:-1]
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - (node.level - 1)] if node.level else []
            target = ".".join([*base, *(node.module.split(".") if node.module else [])])
            found.add(target)
            found.update(f"{target}.{alias.name}" for alias in node.names)
    return found


def uses(imports: set[str], target: str) -> bool:
    return any(name == target or name.startswith(target + ".") for name in imports)


def runtime_faults(source: str, module: str = "spmm_app.x") -> list[str]:
    """Threads, subprocesses, network calls, sleep, coroutines and file writes in a piece of code."""
    imports = imports_of(source, module)
    faults = [f"imports {banned}" for banned in NO_IMPORT + NO_NETWORK if uses(imports, banned)]
    if uses(imports, "time.sleep"):
        faults.append("imports time.sleep")
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.AsyncFunctionDef | ast.Await | ast.AsyncFor | ast.AsyncWith):
            faults.append(f"line {node.lineno}: a coroutine")
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        called = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if called == "sleep":
            faults.append(f"line {node.lineno}: sleep()")
        names_columns = called == "rename" and not node.args and [k.arg for k in node.keywords] == ["columns"]
        if called in WRITERS and not names_columns:  # frame.rename(columns=...) touches no file
            faults.append(f"line {node.lineno}: {called}() writes a file")
        if called in WRITERS_WITH_TARGET and (
            node.args or any(k.arg in {"path_or_buf", "file", "fp"} for k in node.keywords)
        ):
            faults.append(f"line {node.lineno}: {called}() with a target writes a file")
        if called == "open":
            modes = node.args[1:2] + [k.value for k in node.keywords if k.arg == "mode"]
            text = "r" if not modes else modes[0].value if isinstance(modes[0], ast.Constant) else "?"
            if not set(str(text)) <= set("rbt"):
                faults.append(f"line {node.lineno}: open() with mode {text!r}")
    return faults


def layer_faults(module: str, imports: set[str]) -> list[str]:
    this = layer(module)
    faults = []
    if uses(imports, "streamlit") and this not in DRAWS:
        faults.append("imports streamlit outside the pages")
    if uses(imports, "spmm") and this != "engine":
        faults.append("imports the research package")
    faults += [f"imports {target}" for target in BANNED.get(this, ()) if uses(imports, target)]
    if this in FOUNDATIONS:
        others = sorted(n for n in imports if n.startswith("spmm_app.") and n.split(".")[1] != this)
        faults += [f"imports {name}" for name in others]
    return faults


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# ------------------------------------------------------------------------------ the app itself
@pytest.mark.parametrize("path", MODULES, ids=name_of)
def test_browser_rules(path: Path) -> None:
    assert runtime_faults(read(path), name_of(path)) == []


@pytest.mark.parametrize("path", MODULES, ids=name_of)
def test_layers(path: Path) -> None:
    imports = imports_of(read(path), name_of(path), is_package=path.name == "__init__.py")
    assert layer_faults(name_of(path), imports) == []


def test_only_wiring_names_an_adapter() -> None:
    naming = set()
    for path in MODULES:
        imports = imports_of(read(path), name_of(path), is_package=path.name == "__init__.py")
        others = [a for a in ADAPTERS if not uses({name_of(path)}, a)]  # an adapter may name its own parts
        if any(uses(imports, adapter) for adapter in others):
            naming.add(name_of(path))
    assert naming == {"spmm_app.wiring"}


def test_no_way_to_open_the_test_period() -> None:
    """The flag of the research package that opens 2020-2026 is named nowhere in the app."""
    flag = "allow" + "_test"
    skipped = {"node_modules", "__pycache__"}
    kinds = {".py", ".md", ".html", ".mjs", ".sh", ".toml", ".json", ".txt"}
    for path in APP.rglob("*"):
        if path.is_file() and not skipped & set(path.parts) and path.suffix in kinds:
            assert flag not in read(path), f"{path.relative_to(REPO)} names the flag"


# ------------------------------------------------------------------------------ planted faults
@pytest.mark.parametrize(
    "source",
    [
        "import threading",
        "from concurrent.futures import ProcessPoolExecutor",
        "import subprocess",
        "import asyncio\nasyncio.run(main())",
        "import requests",
        "from urllib.request import urlopen",
        "import time\ntime.sleep(1)",
        "from time import sleep",
        "async def f():\n    await g()",
        "open('x.txt', 'w')",
        "open('x.txt', mode='ab')",
        "from pathlib import Path\nPath('x').write_text('a')",
        "from pathlib import Path\nPath('x').rename('y')",
        "from pathlib import Path\nPath('x').rename(target='y')",
        "frame.to_parquet('x.parquet')",
        "frame.to_csv('x.csv')",
        "import json\njson.dump(data, handle)",
        "import numpy as np\nnp.savez('x.npz', a=a)",
    ],
)
def test_a_planted_runtime_fault_is_caught(source: str) -> None:
    assert runtime_faults(source) != []


@pytest.mark.parametrize(
    "source",
    [
        "open('x.txt')",
        "open('x.bin', 'rb')",
        "text = frame.to_csv()",
        "frame.rename(columns={'a': 'b'})",
        "import json\ntext = json.dumps(data)",
        "import time\nt = time.perf_counter()",
        "from pathlib import Path\ntext = Path('x').read_text(encoding='utf-8')",
    ],
)
def test_reading_is_allowed(source: str) -> None:
    assert runtime_faults(source) == []


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("spmm_app.views.lab", "from spmm.methods import make"),
        ("spmm_app.views.lab", "from .. import engine"),
        ("spmm_app.views.lab", "from ..bundle import BundleAdapter"),
        ("spmm_app.services.tables", "import streamlit as st"),
        ("spmm_app.services.tables", "from ..views import frame"),
        ("spmm_app.services.tables", "from .. import wiring"),
        ("spmm_app.services.tables", "import spmm"),
        ("spmm_app.engine", "from .services import diagnostics"),
        ("spmm_app.engine", "import streamlit"),
        ("spmm_app.bundle", "from . import engine"),
        ("spmm_app.ports", "from . import runtime"),
        ("spmm_app.runtime", "from .views import frame"),
        ("spmm_app.charts.lines", "from spmm.metrics import measures"),
    ],
)
def test_a_planted_layer_fault_is_caught(module: str, source: str) -> None:
    assert layer_faults(module, imports_of(source, module)) != []


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("spmm_app.engine", "from spmm.methods import make"),
        ("spmm_app.engine", "from .ports import Capabilities"),
        (
            "spmm_app.views.about",
            "import streamlit as st\nfrom .. import wiring\nfrom ..services import diagnostics",
        ),
        ("spmm_app.services.tables", "from ..ports import Stamp\nfrom ..runtime import Build"),
        ("spmm_app.wiring", "from .engine import EngineAdapter\nfrom .bundle import BundleAdapter"),
        ("spmm_app.content.cards", "from . import glossary"),
    ],
)
def test_a_correct_import_is_not_a_fault(module: str, source: str) -> None:
    assert layer_faults(module, imports_of(source, module)) == []
