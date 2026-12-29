#!/usr/bin/env bash
# Every validation step in order (spec 15 order, with E3b before E3a/E3c: D21).
# Usage:  bash scripts/run_all.sh [--quick]
# These steps made the submitted results. results/selected.json is now frozen, so a full run stops at E0:
# use the notebook, or a copy of the project without results/selected.json (README, section 5.2).
# The test run is NOT part of this script: run `uv run python scripts/40_e4.py --unlock-test --skip-validation`
# once, after checking results/selected.json.
set -euo pipefail
cd "$(dirname "$0")/.."
Q="${1:-}"
uv run python scripts/02_signals.py
uv run python scripts/10_e0.py $Q
uv run python scripts/11_e2a.py $Q
uv run python scripts/12_e1.py $Q
uv run python scripts/13_e2c.py $Q
uv run python scripts/14_e2b_e2d.py $Q
uv run python scripts/15_grids.py $Q
uv run python scripts/20_e3b.py $Q
uv run python scripts/21_e3a_e3c.py $Q
uv run python scripts/22_e3a_lambda0.py $Q
uv run python scripts/40_e4.py $Q
uv run python scripts/23_random_draws.py $Q
if [ -z "$Q" ]; then uv run python scripts/30_select.py; fi
uv run python scripts/90_report.py $Q
