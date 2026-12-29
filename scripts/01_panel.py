"""Step 01: build the daily panel and the calendar from the frozen raw files (spec 01).

Usage:  uv run python scripts/01_panel.py
Writes data/processed/panel.parquet and data/processed/calendar.parquet, and removes the signals
saved from an earlier panel (they are named after the parameters, not after the data).
"""

import logging

import pandas as pd

from spmm.config import default_config
from spmm.data.panel import RawData, big_moves, build_panel, save_panel
from spmm.paths import PROCESSED

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = default_config()
    panel = build_panel(RawData.from_files(), cfg)
    save_panel(panel)
    for old in PROCESSED.glob("signals_*.npz"):
        old.unlink()  # the next step computes them again, in a few seconds
    cal = panel.calendar(cfg)
    pd.DataFrame(
        {
            "decision": cal.decision,
            "execution": [panel.dates[p] if p >= 0 else pd.NaT for p in cal.exe_pos],
            "period": cal.period,
        }
    ).to_parquet(PROCESSED / "calendar.parquet")
    s = panel.dates >= cfg.sample.start
    print(f"trading days in sample: {int(s.sum())}; decision days: {len(cal)}")
    moves = big_moves(panel)
    # vault: rows after the end of validation are counted, not shown (spec 15 §1)
    seen = moves[pd.to_datetime(moves["date"]) <= pd.Timestamp(cfg.periods.validation_end)]
    print(
        f"daily returns above 25% in absolute value up to {cfg.periods.validation_end}: {len(seen)}"
        f" (later rows, not shown: {len(moves) - len(seen)})"
    )
    print(seen.to_string(index=False))
