"""Rebuild every table (CSV and LaTeX) and figure (PDF and PNG) from results/ (spec 16 §6).
Tables 1 and 2 also need the prepared data (panel and signals).

Usage:  uv run python scripts/90_report.py [--quick]
Writes results/tables/ and results/figures/ (or results/quick/... with --quick).
"""

import argparse
import logging

from spmm.experiments.common import load_context
from spmm.paths import RESULTS
from spmm.report import figures, tables

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--quick", action="store_true")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    root = RESULTS / "quick" if args.quick else RESULTS
    ctx = load_context()
    tables.build_all(ctx.market, ctx.signals, root=root, out=root / "tables")
    for f in figures.build_all(root=root, out=root / "figures"):
        print(f)
