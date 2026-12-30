"""The seven method cards, by code."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from .baselines import B1, B2, B3
from .card import PARTS, TITLES, Card
from .multistage import SP_MS
from .scenarios import CC, SP, SP_CVAR

CARDS: Mapping[str, Card] = MappingProxyType(
    {"B1": B1, "B2": B2, "B3": B3, "CC": CC, "SP": SP, "SP-CVaR": SP_CVAR, "SP-MS": SP_MS}
)

__all__ = ["CARDS", "PARTS", "TITLES", "Card"]
