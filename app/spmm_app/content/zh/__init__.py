"""The Chinese texts: English text -> Chinese text, in one module per part of the app.

A text of these modules must keep the ``{names}``, the numbers in «marks», the ``[@references]``, the
formulas and the links of the English one; ``tests/test_app_language.py`` checks it. An English text
that changes needs its key changed here too, or the page falls back to English and the test fails.
"""

from . import (
    cards_baselines,
    cards_multistage,
    cards_scenarios,
    common,
    lab_backtests,
    lab_decision,
    messages,
    results_books,
    results_experiments,
    results_methods,
    study_models,
    study_practice,
    study_problem,
    study_solving,
    words,
)

PARTS = (
    study_problem,
    study_models,
    study_solving,
    study_practice,
    cards_baselines,
    cards_scenarios,
    cards_multistage,
    results_methods,
    results_books,
    results_experiments,
    lab_decision,
    lab_backtests,
    common,
    messages,
    words,
)
TEXTS: dict[str, str] = {english: chinese for part in PARTS for english, chinese in part.TEXTS.items()}
PATTERNS = words.PATTERNS
OPTIONS = words.OPTIONS

__all__ = ["OPTIONS", "PARTS", "PATTERNS", "TEXTS"]
