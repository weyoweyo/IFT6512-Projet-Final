#!/usr/bin/env bash
# The definition of done for a milestone of the demo app (docs/plan-app.md §7).
#
#   bash app/tools/check.sh           every check
#   bash app/tools/check.sh --quick   without the study's own tests and without the browser
#
# The checks do not depend on each other, so they run side by side; each writes its own log. The
# script waits for all of them, prints every log, and fails if one of them failed.
set -uo pipefail
cd "$(dirname "$0")/../.."

QUICK=0
[[ "${1:-}" == "--quick" ]] && QUICK=1
AT_ONCE=4 # test files of the app that run side by side, next to the other checks
STUDY_COMMIT=b0e881e # the commit that the report names: the research code must not differ from it
LOGS=$(mktemp -d)
trap 'rm -rf "$LOGS"' EXIT

lint() { uv run ruff check app && uv run ruff format --check app; }

app_tests() { # one process per test file, a few at a time
  local file name failed=0
  # CC stops its solver after a number of seconds: on a machine that is too busy it stops early, and the
  # tests that compare its books with the saved ones fail.
  export LOGS
  printf '%s\n' app/tests/test_app_*.py | xargs -n 1 -P "$AT_ONCE" bash -c '
    name=$(basename "$0" .py)
    uv run --with-requirements app/requirements.txt pytest "$0" -o addopts="" -q -rs >"$LOGS/$name.out" 2>&1
    echo $? >"$LOGS/$name.code"'
  for file in "$LOGS"/test_app_*.code; do
    name=$(basename "$file" .code)
    if [[ $(<"$file") == 0 ]]; then
      echo "$name: $(tail -1 "$LOGS/$name.out")"
    else
      failed=1
      echo "$name: FAILED"
      cat "$LOGS/$name.out"
    fi
  done
  return $failed
}

frozen_code() {
  if git cat-file -e "${STUDY_COMMIT}^{commit}" 2>/dev/null; then
    if ! git diff --quiet "$STUDY_COMMIT" -- src config.yaml pyproject.toml uv.lock; then
      echo "src/, config.yaml, pyproject.toml or uv.lock differ from commit $STUDY_COMMIT:"
      git diff --stat "$STUDY_COMMIT" -- src config.yaml pyproject.toml uv.lock
      return 1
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
}

study_tests() {
  if [[ $QUICK == 1 ]]; then echo "skipped (--quick)"; else uv run pytest -q; fi
}

site_and_browser() { # the browser test needs the site, so these two follow each other
  uv run python app/tools/build_site.py || return 1
  if [[ $QUICK == 1 ]]; then
    echo "browser test skipped (--quick)"
    return 0
  fi
  [[ -d app/tools/node_modules ]] || npm ci --prefix app/tools || return 1
  node app/tools/e2e.mjs
}

CHECKS=(lint app_tests frozen_code study_tests site_and_browser)
TITLES=("lint" "tests of the app" "the research code is the frozen one" "tests of the study" "site build and browser test")
for check in "${CHECKS[@]}"; do
  (
    "$check" >"$LOGS/$check.log" 2>&1
    echo $? >"$LOGS/$check.result"
  ) &
done
wait

failures=0
for i in "${!CHECKS[@]}"; do
  printf '\n== %s/%s %s\n' "$((i + 1))" "${#CHECKS[@]}" "${TITLES[$i]}"
  cat "$LOGS/${CHECKS[$i]}.log"
  if [[ $(<"$LOGS/${CHECKS[$i]}.result") != 0 ]]; then
    echo "-- FAILED"
    failures=$((failures + 1))
  fi
done
if [[ $failures != 0 ]]; then
  printf '\n%s check(s) failed\n' "$failures"
  exit 1
fi
printf '\nall checks passed\n'
