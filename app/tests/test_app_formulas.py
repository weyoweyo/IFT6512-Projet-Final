"""Every formula of the app is the formula of the report, compared label by label (memo 18, test plan).

Both sides lose what only concerns the layout: spaces, line breaks, alignment marks, labels, and the
commas between two formulas of one line. What remains must be the same text.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from spmm_app.content import formulas
from spmm_app.content.cards import CARDS
from spmm_app.services.quoted import FROM_REPORT

REPO = Path(__file__).resolve().parents[2]
REPORT = (REPO / "reports" / "main.tex").read_text(encoding="utf-8")
LAYOUT = (
    r"\\label\{[^}]*\}",
    r"\\notag",
    r"\\(?:begin|end)\{(?:aligned|align|equation)\}",
    r"\\\\(?:\[[^\]]*\])?",  # a new line, and the space after it
    r"\\q?quad",
    r"\\[;,! ]",
    r"[&\s]",
)
SENTENCE = re.compile(r"\\text\{(?:[^{}]|\{[^{}]*\})*\}")  # words, with a reference to an equation in them
EQUATION = re.compile(r"\\begin\{(equation|align)\}(.*?)\\end\{\1\}", re.DOTALL)


def bare(tex: str) -> str:
    """The formula without its layout."""
    tex = tex.replace(r"\one", r"\mathbf{1}")
    tex = re.sub(r"[,.]\s*(?=\\q?quad)", "", tex)  # a comma between two formulas of the same line
    for pattern in LAYOUT:
        tex = re.sub(pattern, "", tex)
    return tex.rstrip(",.")


def equation(label: str) -> str:
    found = [body for _, body in EQUATION.findall(REPORT) if rf"\label{{{label}}}" in body]
    assert len(found) == 1, label
    return found[0]


def program(label: str) -> tuple[str, str]:
    """The objective of a model of the report, and what comes after "s.t."."""
    objective, _, rest = equation(label).partition(r"\text{s.t.")
    rest = (r"\text{" + rest).replace(r"\text{for every scenario }s", "")
    return bare(objective), bare(SENTENCE.sub("", rest))


@pytest.mark.parametrize("formula", formulas.SHARED, ids=lambda f: f.label)
def test_a_shared_formula_is_the_one_of_the_report(formula: formulas.Formula) -> None:
    assert bare("".join(formula.lines)) == bare(equation(formula.label))
    assert bare(formula.tex) == bare(equation(formula.label))


@pytest.mark.parametrize("method", CARDS)
def test_the_objective_of_a_card_is_the_one_of_the_report(method: str) -> None:
    o = CARDS[method].objective
    want, _ = program(o.label)
    if method == "SP":  # the report writes SP as SP-CVaR with a weight of zero
        want, count = re.subn(r"\+\\lambda\\Bigl\[.*?\\Bigr\]", "", want)
        assert count == 1
    assert bare("".join(o.lines)) == want


@pytest.mark.parametrize("method", [m for m in CARDS if m != "B1"])
def test_the_constraints_of_a_card_are_those_of_the_report(method: str) -> None:
    """Each constraint of the card is in the report, and the card leaves none out."""
    card = CARDS[method]
    _, rest = program(card.objective.label)
    for constraint in card.constraints:
        if constraint.tex:
            tex = bare(constraint.tex)
            assert rest.count(tex) == 1, (method, constraint.tex)
            rest = rest.replace(tex, "")
    left = rest.strip(",.")
    if method == "SP":  # the two constraints of the CVaR belong to the card of SP-CVaR
        assert left == r"z_s\ge\ell_s-\etaz_s\ge0", left
    elif method == "B2":  # "... for the single scenario (alpha, sigma)", a sentence of the card
        assert left == r"(\alpha_t,\bar\sigma)" and f"${left}$" in card.constraints[1].says
    else:
        assert left == "", (method, left)


def test_every_model_of_the_report_has_its_card() -> None:
    labels = set(re.findall(r"\\label\{(eq:[a-zA-Z0-9]+)\}", REPORT))
    assert labels == {f.label for f in formulas.SHARED} | {c.objective.label for c in CARDS.values()}


@pytest.mark.parametrize(
    ("right", "wrong"),
    [
        (r"a^\top x^+", r"a^\top x^-"),
        (r"\sum_sp_s\delta_s\le\varepsilon", r"\sum_sp_s\delta_s\ge\varepsilon"),
        (r"\frac{1}{1-\beta}", r"\frac{1}{\beta}"),
        (r"x\le1", r"x\le 1.5"),
    ],
)
def test_a_planted_difference_is_seen(right: str, wrong: str) -> None:
    assert bare(right) != bare(wrong)


def test_the_layout_alone_makes_no_difference() -> None:
    assert bare(r"a&=b,\qquad c\le\one,") == bare(formulas.aligned(("a&=b", r"c&\le\mathbf{1}")))


def test_the_numbers_taken_from_the_report_stand_there() -> None:
    text = " ".join(REPORT.split())
    digits = str.maketrans("", "", "{}\\,$ ")
    for name, (value, words) in FROM_REPORT.items():
        assert words in text, name
        assert value.replace("−", "-").translate(digits) in words.translate(digits), (name, value)
