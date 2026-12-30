"""The method cards and the texts of the study: complete, true to the settings, the results and the code."""

from __future__ import annotations

import ast
import json
import re
from dataclasses import fields, is_dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from lab import RESULTS, STORE

from spmm_app import content
from spmm_app.content.cards import CARDS, PARTS, TITLES
from spmm_app.content.cards.card import Code
from spmm_app.content.methods import METHODS
from spmm_app.content.setup import LISTS, PARAMETERS
from spmm_app.ports import STUDY, DecisionRequest, PortError
from spmm_app.services import cards, lessons, words
from spmm_app.services.references import References, link
from spmm_app.views.study import backtest, data, limits, practice, signals, workflow

REPO = Path(__file__).resolve().parents[2]
APP = REPO / "app" / "spmm_app"
CONFIG = yaml.safe_load((REPO / "config.yaml").read_text(encoding="utf-8"))
CHOSEN = json.loads((REPO / "results" / "selected.json").read_text(encoding="utf-8"))["settings"]


def config(path: str):
    found = CONFIG
    for key in path.split("."):
        found = found[key]
    return found


def leaves(part):
    """Every text of a part of a card."""
    if isinstance(part, str):
        yield part
    elif isinstance(part, tuple):
        for p in part:
            yield from leaves(p)
    elif is_dataclass(part):
        for f in fields(part):
            yield from leaves(getattr(part, f.name))


# ------------------------------------------------------------------------------ the twelve parts
def test_every_method_has_its_card_with_the_same_twelve_parts() -> None:
    assert tuple(CARDS) == METHODS
    assert len(PARTS) == 12 and tuple(TITLES) == PARTS


@pytest.mark.parametrize("method", METHODS)
def test_no_part_of_a_card_is_empty(method: str) -> None:
    card = CARDS[method]
    for part in PARTS:
        found = getattr(card, part)
        assert found, (method, part)
        assert len(" ".join(leaves(found))) > 60, (method, part)
    s, j = card.stages, card.judged
    assert all((s.known_today, s.decided_today, s.seen_later, s.decided_later))
    assert j.strengths and j.weaknesses and j.twins
    assert all(t.method in METHODS and t.method != method for t in j.twins)
    assert all(r.says for r in (*card.objective.terms, *card.constraints))
    assert card.theory.code


@pytest.mark.parametrize("method", METHODS)
def test_a_written_card_leaves_no_mark_open(method: str) -> None:
    facts = cards.facts(RESULTS, method)
    text = "\n".join(leaves(cards.written(CARDS[method], facts, References(RESULTS))))
    assert not re.search(r"[«»]|(?<!\w)@[A-Z]|\bnan\b|\binf\b", text)
    assert "https://doi.org/" in text  # its theory names a source


def test_an_unknown_number_or_reference_is_an_error() -> None:
    with pytest.raises(PortError, match="unknown number 'no_such'"):
        words.fill("a «no_such» b", {})
    with pytest.raises(PortError, match="cites Nobody1900"):
        References(RESULTS).cite("see [@Nobody1900]")


def test_the_address_of_a_reference_is_safe_in_a_text() -> None:
    from urllib.parse import quote

    records = References(RESULTS).records
    with_doi = [r for r in records.values() if "doi" in r]
    assert len(with_doi) > 20
    for r in [*with_doi, {"doi": "10.1002/(SICI)1096-9934(199901)19:1<1::AID>3.0.CO;2-B"}]:
        assert link(r) == "https://doi.org/" + quote(r["doi"], safe="/")


# ------------------------------------------------------------------------------ settings and parameters
@pytest.mark.parametrize("name", PARAMETERS)
def test_a_parameter_of_the_texts_is_the_one_of_the_study(name: str) -> None:
    key, value = PARAMETERS[name]
    assert config(key) == value


@pytest.mark.parametrize("name", LISTS)
def test_a_list_of_candidates_is_the_one_of_the_study(name: str) -> None:
    key, values = LISTS[name]
    assert tuple(config(key)) == values
    assert CHOSEN[name] in values


def test_the_settings_in_the_texts_are_the_frozen_ones() -> None:
    said = cards.fixed(RESULTS)
    for name in ("n", "lam", "lam_mv", "H", "lam_ms"):
        assert float(said[name]) == CHOSEN[name], name
    assert said["eps"] == f"{100 * CHOSEN['eps']:g}%" and said["cc_form"] == CHOSEN["cc_form"]
    assert cards.facts(RESULTS, "CC")["n_cc"] == str(config("saa.n_chance"))
    # typed in two pages, because infinity has a sign of its own
    assert dict((s[0], s[2]) for s in backtest.SETTINGS)["Weight of past weeks, $b$ and $\\tau$"] == "0.15; ∞"
    assert (CHOSEN["b"], CHOSEN["tau"]) == (0.15, float("inf"))


@pytest.mark.parametrize(
    ("method", "setting", "name"),
    [
        ("B3", 0, "lam_mv"),
        ("CC", 0, "eps"),
        ("SP", 0, "n"),
        ("SP-CVaR", 0, "lam"),
        ("SP-MS", 0, "H"),
        ("SP-MS", 1, "lam_ms"),
    ],
)
def test_a_card_lists_every_candidate_that_was_tried(method: str, setting: int, name: str) -> None:
    tried = CARDS[method].settings[setting].tried
    unit = 100 if "%" in tried else 1
    assert [float(x.strip("% ").replace(",", "")) / unit for x in tried.split(", ")] == list(LISTS[name][1])


def test_the_numbers_typed_in_the_pages_are_those_of_the_study() -> None:
    universe = RESULTS.facts("universe")
    count = pd.Series([s for r in universe["instruments"] for s in r["sleeves"]]).value_counts()
    assert {name: int(n) for name, n, _, _ in signals.SLEEVES} == count.to_dict()
    groups = [int(re.search(r"\((\d+)\)", row[0])[1]) for row in data.KINDS]
    assert sum(groups) == len(universe["instruments"]) == 30
    assert sum(int(rows) for _, rows, _, _ in limits.ROWS) == len(universe["limits"]) == 24
    assert limits.ROWS[1][3] == f"{100 * (1 - config('limits.c_min')):.0f}% of the NAV"
    assert (
        "at most 10% of the usual daily volume" in limits.WEIGHTS and config("liquidity.trade_share") == 0.1
    )
    assert "+0.7" in limits.COST and config("costs.impact_k") == 0.7
    assert "trade of 1% of the NAV" in limits.COST and config("costs.allowance_trade_share_of_nav") == 0.01
    assert "pay 0.5% per year" in limits.OTHER and config("costs.short_fee_annual") == 0.005
    assert lessons.FIRST_DAY == pd.Timestamp(config("sample.start"))
    tree_alone = pd.read_csv(REPO / "results" / "tables" / "table6_H.csv")
    assert f"The {len(tree_alone)} settings of the tree alone" in " ".join(backtest.LOG.split())


# ------------------------------------------------------------------------------ results
@pytest.mark.parametrize("period", ["validation", "test"])
def test_the_results_of_a_card_are_those_of_table_8(period: str) -> None:
    table = pd.read_csv(REPO / "results" / "tables" / f"table8_{period}.csv", index_col="measure")
    p = period[0]
    for method in METHODS:
        facts, run = cards.facts(RESULTS, method), table[method].astype(float)
        assert facts[f"ret_{p}"] == words.percent(run["net_annual_return"]), method
        assert facts[f"sharpe_{p}"] == words.number(run["sharpe"], 2), method
        assert facts[f"vol_{p}"] == words.percent(run["volatility"]), method
        assert facts[f"dd_{p}"] == words.percent(run["max_drawdown"], 0), method
        assert facts[f"above_{p}"] == words.percent(run["breach_freq"]), method
        assert facts[f"lev_{p}"] == words.number(run["leverage_mean"], 1), method


# ------------------------------------------------------------------------------ the size of the models
def sizes() -> dict[str, tuple[int, int, int]]:
    """Variables, constraints and binary variables of the model of each method on one stored date."""
    from spmm.methods import make
    from spmm.models import chance, multistage, twostage
    from spmm.models.build import ModelBuilder
    from spmm.models.common import add_first_stage
    from spmm.scenarios import ScenarioSet

    date = "2013-07-03"
    STORE.capabilities()
    engine, j = STORE._decision_store().engine(DecisionRequest.of(date, "SP", STUDY))
    week = engine.week(j, 1e8, STORE.saved(date, "SP").start)
    inputs, beta = week.inputs(), config("risk.beta")
    sample = week.sample(inputs.alpha, CHOSEN["n"])
    mean, multiplier = sample.mean()
    one = ScenarioSet(R=mean[None], sigma=np.array([multiplier]), p=np.array([1.0]), days=np.array([-1]))
    b3 = ModelBuilder()
    add_first_stage(b3, inputs, trade_cost=True)
    many = week.sample(inputs.alpha, config("saa.n_chance"))
    ms = STORE.saved(date, "SP-MS")
    state = {"ms_w": ms.allocation.tolist(), "ms_j": j}
    tree, sleeves = make("SP-MS").tree_inputs(engine.week(j, 1e8, ms.start, state))
    models = {
        "B2": twostage.build_model(inputs, one, 0.0, beta)[0],
        "B3": b3.build(),
        "CC": chance.build_model(inputs, many, CHOSEN["eps"], CHOSEN["cc_form"])[0],
        "SP": twostage.build_model(inputs, sample, 0.0, beta)[0],
        "SP-CVaR": twostage.build_model(inputs, sample, CHOSEN["lam"], beta)[0],
        "SP-MS": multistage.extensive_form(tree, sleeves)[0],
    }
    found = {name: (*m.shape, len(many.p) if name == "CC" else 0) for name, m in models.items()}
    return found | {"tree": (tree.n_paths, tree.n_nodes, 0)}


def test_a_card_gives_the_size_of_the_model_that_is_solved() -> None:
    from spmm_app.views.study import solving

    found = sizes()
    for method, (first, second, binary) in found.items():
        if method == "tree":
            assert f"{first} paths and {second} dots" in solving.TREE
            continue
        s = CARDS[method].solved
        got = {first, second}
        if binary:  # the constants that are not needed vary with the week, so the card says "about"
            assert s.integers == binary and s.variables in got
            assert abs(max(got) - s.constraints) < 0.05 * s.constraints, (method, got)
        else:
            assert got == {s.variables, s.constraints}, (method, got)
    assert CARDS["B1"].solved.variables is None


# ------------------------------------------------------------------------------ links to the code
def named_code() -> list[tuple[str, Code]]:
    """Every link to the code: those of the cards, and those written in the pages of the study."""
    found = [(m, c) for m, card in CARDS.items() for c in card.theory.code]
    for path in sorted((APP / "views" / "study").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Code":
                found.append((path.stem, Code(*(ast.literal_eval(a) for a in node.args))))
    return found


def test_every_link_to_the_code_opens_a_file_that_defines_the_name() -> None:
    named = named_code()
    assert len(named) > 40
    for where, code in named:
        source = REPO / code.path
        assert source.is_file(), (where, code)
        names = {
            n.name
            for n in ast.walk(ast.parse(source.read_text(encoding="utf-8")))
            if isinstance(n, (ast.FunctionDef, ast.ClassDef))
        }
        assert code.name in names, (where, code)


def test_the_workflow_page_names_scripts_and_commands_that_exist() -> None:
    scripts = {p.name for p in (REPO / "scripts").glob("*.py")}
    for _, _, _, named in workflow.EXPERIMENTS:
        if named.endswith(".py"):
            assert named in scripts
        else:  # "22, 23, 24" or "90 to 93"
            numbers = [int(n) for n in re.findall(r"\d+", named)]
            if "to" in named:
                numbers = list(range(numbers[0], numbers[1] + 1))
            assert all(any(s.startswith(f"{n}_") for s in scripts) for n in numbers), named
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    repeat = workflow.REPEAT.replace("«repository»", content.REPOSITORY_URL)
    commands = re.search(r"```bash\n(.*?)```", repeat, re.DOTALL)[1].strip().splitlines()
    assert len(commands) == 5
    for line in commands:
        assert line in readme, line
    tests = sum(
        len(re.findall(r"^def test_", p.read_text(encoding="utf-8"), re.MULTILINE))
        for p in (REPO / "tests").glob("test_*.py")
    )
    said = int(re.search(r"\*\*(\d+) automatic tests\*\*", workflow.QUALITY)[1])
    assert tests <= said and f"all {said} tests" in readme  # a test with parameters counts several times


def test_the_real_week_names_files_of_the_study() -> None:
    for step in practice.STEPS:
        for name in re.findall(r"`([^`]+)`", step.study):
            assert (REPO / "src" / "spmm" / name).exists(), name


# ------------------------------------------------------------------------------ what the app never says
FORBIDDEN = (
    r"\bbeats?\b",
    r"\bbest\b",
    r"\boptimal settings\b",
    r"\bworst case\b",
    r"\bprobability of skill\b",
    r"\bout-of-sample\b",
    r"\bwe recommend\b|\byou should (buy|sell|invest|hold)\b|\bshould invest\b",
    r"\bguarantee",
    r"\bproves? that\b",
)


def said_by(source: str) -> list[str]:
    """The texts of a module, without its documentation and without the names of numbers."""
    tree = ast.parse(source)
    skip = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr):
            skip.add(id(body[0].value))
        if isinstance(node, ast.Subscript):
            skip.add(id(node.slice))
    texts = [
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip
    ]
    return [re.sub(r"«[^»]*»", "", t) for t in texts]


TEXTS = [*(APP / "content").rglob("*.py"), *(APP / "views").rglob("*.py"), *(APP / "charts").rglob("*.py")]


@pytest.mark.parametrize("path", TEXTS, ids=lambda p: str(p.relative_to(APP)))
def test_a_page_never_says_what_the_memo_forbids(path: Path) -> None:
    for text in said_by(path.read_text(encoding="utf-8")):
        for pattern in FORBIDDEN:
            assert not re.search(pattern, " ".join(text.split()), re.IGNORECASE), (pattern, text)


def test_a_planted_claim_is_found() -> None:
    source = '"""CC beats all, in a docstring."""\nTEXT = "CC beats\\nB3"\nN = f["best"]\n'
    assert said_by(source) == ["CC beats\nB3"]
    assert any(re.search(p, "the best method") for p in FORBIDDEN)
