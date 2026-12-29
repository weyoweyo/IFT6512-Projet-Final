"""Shared command-line options of the scripts in ``scripts/``."""

from __future__ import annotations

import argparse
import logging

from spmm.config import default_config
from spmm.experiments.common import Context, load_context


def parser(description: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=description)
    p.add_argument(
        "--quick",
        action="store_true",
        help="smoke run on a few dates or weeks; results go to results/quick/ and select nothing",
    )
    p.add_argument(
        "--processes",
        type=int,
        default=None,
        help="worker processes (default: experiments.processes in config.yaml)",
    )
    return p


def context(args: argparse.Namespace) -> Context:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = default_config()
    if args.processes is not None:
        cfg = cfg.override(experiments={"processes": int(args.processes)})
    return load_context(cfg=cfg, quick=args.quick)


def show(obj) -> None:
    """Print a result: data frames in full, dictionaries one key per line."""
    import pandas as pd

    if isinstance(obj, pd.DataFrame):
        with pd.option_context("display.width", 200, "display.max_columns", 40):
            print(obj.to_string(index=False))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            print(f"{k}: {v}")
    else:
        print(obj)
