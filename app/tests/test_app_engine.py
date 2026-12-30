"""The engine adapter: the frozen settings, the code version found here and the two known answers."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

import build_site
from spmm_app import content
from spmm_app.engine import EngineAdapter
from spmm_app.ports import Capabilities, PortError, SolverCheck

REPO = Path(__file__).resolve().parents[2]
SELECTED = json.loads((REPO / "results" / "selected.json").read_text(encoding="utf-8"))


def test_frozen_settings_come_from_the_study_file() -> None:
    frozen = EngineAdapter().frozen()
    assert frozen.code_version == SELECTED["code_version"]
    assert dict(frozen.settings) == SELECTED["settings"]
    assert frozen.frozen_at == SELECTED["frozen_at"]
    with pytest.raises(TypeError):
        frozen.settings["lam"] = 1.0  # read-only


def test_reading_the_frozen_settings_loads_no_solver() -> None:
    """The pages that only read saved results must not depend on the research package."""
    code = (
        "import sys; sys.path.insert(0, 'app')\n"
        "from spmm_app.engine import EngineAdapter\n"
        "print(EngineAdapter().frozen().code_version)\n"
        "loaded = [m for m in ('spmm', 'highspy', 'clarabel', 'scipy', 'pandas') if m in sys.modules]\n"
        "assert not loaded, loaded\n"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == SELECTED["code_version"]


def test_the_frozen_code_is_loaded_and_both_solvers_give_the_known_answers() -> None:
    caps = EngineAdapter().capabilities()
    assert caps.error is None
    assert caps.code_version == caps.expected_code_version == SELECTED["code_version"]
    lp, qp = caps.checks
    assert lp.ok and lp.found == pytest.approx(-1.0, abs=1e-9)  # min -x - y, x + y <= 1, x, y >= 0
    assert qp.ok and qp.found == pytest.approx(0.25, abs=1e-6)  # min (x^2 + y^2)/2, x + y = 1
    assert qp.solution == pytest.approx((0.5, 0.5), abs=1e-6)
    assert caps.can_solve


def test_three_ways_to_compute_the_code_version_agree() -> None:
    """The study's function, the site builder's copy of its recipe, and the frozen value."""
    from spmm.experiments.common import code_version

    assert build_site.frozen_code_version(build_site.collect()) == code_version() == SELECTED["code_version"]


def test_a_missing_settings_file_is_a_named_error(tmp_path: Path) -> None:
    with pytest.raises(PortError, match="selected.json"):
        EngineAdapter(root=tmp_path).frozen()


def test_another_copy_of_the_research_package_is_refused(tmp_path: Path, monkeypatch) -> None:
    """A tree that is not the one the package was loaded from cannot pass as the frozen code."""
    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "selected.json").write_text(json.dumps(SELECTED), encoding="utf-8")
    monkeypatch.setattr(sys, "path", list(sys.path))  # the adapter adds its tree to the path
    EngineAdapter().capabilities()  # the package is now loaded from the repository
    caps = EngineAdapter(root=tmp_path).capabilities()
    assert caps.code_version is None and not caps.can_solve
    assert "another copy" in caps.error


def check(**changes) -> SolverCheck:
    base = dict(solver="s", problem="p", expected=0.25, tolerance=1e-6, found=0.25, solution=(0.5, 0.5))
    return SolverCheck(**{**base, "expected_solution": (0.5, 0.5), **changes})


def test_a_check_passes_only_with_the_known_value_and_point() -> None:
    assert check().ok
    assert not check(found=0.2501).ok
    assert not check(found=None).ok
    assert not check(error="ImportError: no solver").ok
    assert not check(solution=(0.4, 0.6)).ok
    assert not check(solution=(0.5,)).ok
    assert check(expected_solution=(), solution=(0.9, 0.1)).ok  # the optimum is not unique


def test_the_lab_opens_only_when_everything_agrees() -> None:
    good = (check(), check())
    assert Capabilities("abc", "abc", good).can_solve
    assert not Capabilities("abc", "abd", good).can_solve  # other code
    assert not Capabilities("abc", None, (), "ImportError").can_solve  # package not loaded
    assert not Capabilities("abc", "abc", ()).can_solve  # nothing was checked
    assert not Capabilities("abc", "abc", (check(), check(found=1.0))).can_solve  # a wrong answer


def test_the_report_names_the_commit_shown_on_the_about_page() -> None:
    report = (REPO / "reports" / "main.tex").read_text(encoding="utf-8")
    assert content.REPORT_COMMIT in report
