"""Freeze every value selected on validation in results/selected.json, with the code version.

Usage:  uv run python scripts/30_select.py
After this step the test run (scripts/40_e4.py --unlock-test) may start, once.
"""

import argparse
import json

from spmm.experiments.e4 import freeze

if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(freeze()["settings"], indent=1))
