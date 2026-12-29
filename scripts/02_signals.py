"""Step 02: scores, sleeve portfolios, IC and alpha at every decision day (specs 02-08).
Tables 1 and 2 of the report.

Usage:  uv run python scripts/02_signals.py [--rebuild]
Writes data/processed/signals_<last date>_<hash>.npz and results/tables/table1_*, table2_*.
"""

import argparse
import logging

from spmm.experiments.common import load_context
from spmm.report.tables import table1_instruments, table2_sleeves
from spmm.signals import Signals

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rebuild", action="store_true", help="ignore the cache and rebuild the signals")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ctx = load_context()
    if args.rebuild:
        ctx.signals = Signals.load_or_build(ctx.market, use_cache=False)
    table1_instruments(ctx.market)
    print(table2_sleeves(ctx.market, ctx.signals).to_string(index=False))
