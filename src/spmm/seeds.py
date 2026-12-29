"""Deterministic random streams (spec 16 §4).

A seed is the first 8 bytes of SHA-256 of the tuple of its arguments. Python's
built-in ``hash`` is not used: it is salted per process. The base is
``seeds.base`` of config.yaml unless given.
"""

from __future__ import annotations

import hashlib
from functools import cache

import numpy as np


@cache
def _config_base() -> int:
    from spmm.config import default_config

    return int(default_config().seeds.base)


def seed_of(*parts: object, base: int | None = None) -> int:
    """Integer seed for the given labels, e.g. ``seed_of("2015-08-26", "E2a", 3)``."""
    b = _config_base() if base is None else int(base)
    text = "|".join([str(b), *[str(p) for p in parts]])
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")


def rng(*parts: object, base: int | None = None) -> np.random.Generator:
    """A fresh generator for the given labels."""
    return np.random.default_rng(seed_of(*parts, base=base))
