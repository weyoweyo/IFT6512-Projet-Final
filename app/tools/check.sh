#!/usr/bin/env bash
# The definition of done for a milestone of the demo app (docs/plan-app.md §7).
#
#   bash app/tools/check.sh           every check
#   bash app/tools/check.sh --quick   without the study's own tests and without the browser
#
# It stops at the first check that fails.
set -euo pipefail
cd "$(dirname "$0")/../.."

QUICK=0
[[ "${1:-}" == "--quick" ]] && QUICK=1
APP=(uv run --with-requirements app/requirements.txt)
STUDY_COMMIT=b0e881e # the commit that the report names: the research code must not differ from it
step() { printf '\n== %s\n' "$1"; }

step "1/6 lint"
uv run ruff check app
uv run ruff format --check app

step "2/6 tests of the app"
"${APP[@]}" pytest app/tests -q

step "3/6 the research code is the frozen one"
if git cat-file -e "${STUDY_COMMIT}^{commit}" 2>/dev/null; then
  if ! git diff --quiet "$STUDY_COMMIT" -- src config.yaml pyproject.toml uv.lock; then
    echo "src/, config.yaml, pyproject.toml or uv.lock differ from commit $STUDY_COMMIT:"
    git diff --stat "$STUDY_COMMIT" -- src config.yaml pyproject.toml uv.lock
    exit 1
  fi
  echo "src/, config.yaml, pyproject.toml and uv.lock are those of commit $STUDY_COMMIT"
else
  echo "commit $STUDY_COMMIT is not in this clone: comparison skipped"
fi
uv run python - <<'PY'
import json
from spmm.experiments.common import code_version
from spmm.paths import SELECTED

frozen = json.loads(SELECTED.read_text(encoding="utf-8"))["code_version"]
found = code_version()
print(f"code version {found} (frozen: {frozen})")
raise SystemExit(0 if found == frozen else 1)
PY

step "4/6 tests of the study"
if [[ $QUICK == 1 ]]; then echo "skipped (--quick)"; else uv run pytest -q; fi

step "5/6 site build"
uv run python app/tools/build_site.py

step "6/6 browser test"
if [[ $QUICK == 1 ]]; then
  echo "skipped (--quick)"
else
  [[ -d app/tools/node_modules ]] || npm ci --prefix app/tools
  node app/tools/e2e.mjs
fi

printf '\nall checks passed\n'
