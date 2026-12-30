"""The seven methods: codes in their fixed order, names, and family (report, Table 2)."""

from __future__ import annotations

from .language import t

METHODS = ("B1", "B2", "B3", "CC", "SP", "SP-CVaR", "SP-MS")

NAMES = {
    "B1": "equal-risk rule",
    "B2": "mean-value model",
    "B3": "mean–variance model",
    "CC": "chance-constrained model",
    "SP": "two-stage model, risk-neutral",
    "SP-CVaR": "two-stage model with CVaR",
    "SP-MS": "two-stage model guided by the multistage model",
}

BASELINES = ("B1", "B2", "B3")
STOCHASTIC = ("CC", "SP", "SP-CVaR", "SP-MS")

PERIOD_NAMES = {"validation": "Validation 2013–2019", "test": "Test 2020–2026"}


def full_name(code: str) -> str:
    return t("{method}, {name}", method=code, name=NAMES[code])
