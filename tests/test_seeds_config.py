"""Spec 16 items 2 and 4: seeds and configuration."""

from __future__ import annotations

import io
import subprocess
import sys
import tokenize

import numpy as np
import pytest

from spmm.config import default_config
from spmm.paths import ROOT
from spmm.seeds import rng, seed_of


def test_seed_is_stable_across_processes():
    code = "from spmm.seeds import seed_of; print(seed_of('2015-08-26', 'E2a', 3))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert int(out) == seed_of("2015-08-26", "E2a", 3)


def test_seed_changes_with_replication_and_base():
    assert seed_of("2015-08-26", "E2a", 3) != seed_of("2015-08-26", "E2a", 4)
    assert seed_of("x", base=1) != seed_of("x", base=2)
    assert seed_of("x") == seed_of("x", base=int(default_config().seeds.base))


def test_same_labels_same_stream():
    assert np.array_equal(rng("a", 1).random(5), rng("a", 1).random(5))
    assert not np.array_equal(rng("a", 1).random(5), rng("a", 2).random(5))


def test_config_override_is_a_copy():
    cfg = default_config()
    alt = cfg.override(costs={"cost_multiplier": 2.0})
    assert float(alt.costs.cost_multiplier) == 2.0
    assert float(cfg.costs.cost_multiplier) == 1.0
    assert float(alt.costs.impact_k) == float(cfg.costs.impact_k)


def test_config_holds_the_key_values():
    cfg = default_config()
    assert float(cfg.vol.phi) == 0.94
    assert int(cfg.seeds.base) == 6512
    assert float(cfg.penalties.M) == 0.05
    assert float(cfg.risk.beta) == 0.95


# Literals that must live in config.yaml only (spec 16 §8 item 4). Allowed exceptions, each a
# descriptive statistic and not a model setting: the 5% and 95% quantiles in the E2b summary.
LITERALS = {"0.94", "0.05", "6512", "0.9"}
ALLOWED = {("experiments/e2b.py", "0.05")}


def _code_literals(path):
    """Numeric literals in code, ignoring comments and strings (docstrings included)."""
    toks = tokenize.generate_tokens(io.StringIO(path.read_text()).readline)
    return [(t.string, t.start[0]) for t in toks if t.type == tokenize.NUMBER]


def test_no_config_literal_in_source():
    hits = []
    src = ROOT / "src" / "spmm"
    for path in src.rglob("*.py"):
        rel = path.relative_to(src).as_posix()
        if rel == "config.py":
            continue
        for lit, line in _code_literals(path):
            if lit in LITERALS and (rel, lit) not in ALLOWED:
                hits.append(f"{rel}:{line} {lit}")
    assert not hits, "values that belong in config.yaml: " + ", ".join(hits)


@pytest.mark.parametrize("name", ["phi", "warmup_days", "floor_median_share", "floor_annual"])
def test_vol_section_present(name):
    assert name in default_config().vol
