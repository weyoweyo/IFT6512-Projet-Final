"""A request of the lab as settings and configuration of the study. No file is changed."""

from __future__ import annotations

from dataclasses import replace

from spmm.config import Config, default_config
from spmm.methods import Settings

from ..ports import DecisionRequest


def frozen_settings(selected: dict) -> Settings:
    """The study's defaults with every value that it selected and froze."""
    keep = {k: v for k, v in selected.items() if k in Settings.__dataclass_fields__}
    return Settings.defaults(default_config()).with_(**keep)


def settings_of(request: DecisionRequest, frozen: Settings) -> Settings:
    return frozen.with_(**{k: v for k, v in request.changes if k in Settings.__dataclass_fields__})


def config_of(request: DecisionRequest) -> Config:
    """The study's configuration with the limits, trade cap and costs that the visitor chose."""
    asked = dict(request.changes)
    cfg = default_config()
    if "leverage" in asked:
        cfg = cfg.override(limits={"leverage": asked["leverage"]})
    if "trade_share" in asked:
        cfg = cfg.override(liquidity={"trade_share": asked["trade_share"]})
    if "cost_multiplier" in asked:
        cfg = cfg.override(costs={"cost_multiplier": asked["cost_multiplier"]})
    return cfg


def weighted(signals, request: DecisionRequest):
    """Sleeve weights q: the skill estimate of each sleeve, IC_k, times q_k.

    The forecast is linear in the IC, so this is ``alpha(weights=q)`` of the study, and the expected
    returns of the sleeves inside the tree of SP-MS follow. B1 uses no forecast and does not change.
    """
    q = dict(request.changes).get("sleeve_weights")
    return signals if q is None else replace(signals, IC=signals.IC * q)
