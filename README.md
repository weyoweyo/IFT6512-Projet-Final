# Stochastic programming for a multi-strategy, multi-asset portfolio

Final project of IFT6512 *Programmation stochastique* (Université de Montréal, Autumn 2026).

A fund with a NAV of $100M rebalances a leveraged book of 30 instruments (sector, country and
commodity ETFs; equity index and Treasury futures) every week. Five rule-based strategies
("sleeves": BETA, TREND, CARRY, COUNTRY, SECTOR) give return forecasts. Three stochastic programs
build the book: a chance-constrained model, a two-stage recourse model with CVaR, and a multistage
allocation solved by the extensive form, progressive hedging and SDDP. They are compared with three
baselines in a weekly backtest with daily accounting, validation 2013–2019 and test 2020–2026.

All code is in the Python package `spmm` under `src/`. `CODE_STRUCTURE.md` explains the modules;
`memory.md` and `progress.md` hold the project context, the decisions taken and the status.

**Status.** Complete: the full validation run and the single test run were done on 29 December 2026
with frozen settings (see `progress.md`). To reproduce the report, see §3.1.

---

## 1. Build the local environment

The project uses [uv](https://docs.astral.sh/uv/) to install Python 3.12 and the exact package
versions recorded in `uv.lock`. Nothing is installed outside the project folder, except uv
itself, uv's download cache and, if you register it, a Jupyter kernel entry.

### 1.1 What you need

| | |
|---|---|
| Operating system | macOS 13 or later, or Linux (x86-64 or arm64). Windows works with the same commands in PowerShell, but has not been tested |
| Disk | About 1 GB: the virtual environment (~0.7 GB), the data (~45 MB) and the results |
| Memory | 8 GB or more recommended (the test machine has 16 GB; peak use was not measured) |
| Internet | Needed to install the packages and to download the data, once. Not needed afterwards: the tests and every experiment run offline |
| Git | Any recent version |

Tested on macOS 26.6 (Apple M4, arm64, 8 cores, 16 GB) with uv 0.11.28 and Python 3.12.13.

### 1.2 Install uv

Pick one of these:

```bash
# macOS or Linux: official installer (installs into ~/.local/bin)
curl -LsSf https://astral.sh/uv/install.sh | sh

# macOS with Homebrew
brew install uv

# any system with Python and pipx
pipx install uv
```

On Windows: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`.

Open a new terminal (so that the new `PATH` is read) and check:

```bash
uv --version          # uv 0.11 or later
```

If the command is not found, add `~/.local/bin` to your `PATH`, for example
`echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc` and open a new terminal.

### 1.3 Get the code

```bash
git clone <url-of-this-repository> IFT6512-Projet-Final
cd IFT6512-Projet-Final
```

Every command below is run from this folder.

### 1.4 Install Python and all the dependencies

```bash
uv sync
```

This one command:

1. downloads a standalone Python 3.12 if none is found on the machine (`requires-python` is
   `>=3.12,<3.13`; to install it beforehand, run `uv python install 3.12`);
2. creates the virtual environment `.venv/` in the project folder;
3. installs the exact versions of `uv.lock`, the package `spmm` itself in editable mode, and the
   development tools (the `dev` group is installed by default).

The main packages and the versions in the lock file:

| Package | Version | Used for |
|---|---|---|
| numpy, scipy, pandas, pyarrow | 2.6, 1.18, 3.1, 27.0 | arrays, statistics, data frames, parquet files |
| highspy | 1.16.1 | HiGHS: every LP and MILP (dual simplex, branch and bound) |
| clarabel | 0.11.1 | interior-point QP: baseline B3 and the progressive-hedging subproblems |
| matplotlib | 3.11 | figures |
| yfinance, requests | 1.9.0, 2.34 | the data download (step 00 only) |
| pyyaml | 6.0 | `config.yaml` |
| pytest, scikit-learn, ruff | 9.2, 1.10, 0.17 | tests (scikit-learn only as a reference in one test), lint |
| jupyterlab, ipykernel, nbconvert | 4.7, 7.4, 7.18 | the notebook |

Use `uv sync --no-dev` for a minimal install without the tests and the notebook.

### 1.5 Check the installation

```bash
uv run python -c "import spmm, highspy, clarabel; print('ok')"
uv run pytest -m "not data"        # the 92 tests that need no data, a few seconds
```

`uv run <command>` runs a command inside `.venv/` without activating it. To activate the
environment instead: `source .venv/bin/activate` (macOS, Linux) or `.venv\Scripts\activate`
(Windows); then `python`, `pytest` and `jupyter` can be called directly.

### 1.6 Jupyter

Register the environment as a Jupyter kernel once:

```bash
uv run python -m ipykernel install --user --name spmm --display-name "Python 3.12 (spmm)"
```

Then start JupyterLab and open `notebooks/run_project.ipynb`; choose the kernel
**Python 3.12 (spmm)** if Jupyter asks:

```bash
uv run jupyter lab
```

In Visual Studio Code: open the notebook, click *Select Kernel* and choose the interpreter
`.venv/bin/python` of this folder (or the kernel "Python 3.12 (spmm)").

To remove the kernel later: `uv run jupyter kernelspec uninstall spmm`.

### 1.7 Without uv

uv is the supported route. If it cannot be used, a plain virtual environment works, but the package
versions are not pinned by the lock file:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e .
pip install pytest scikit-learn ruff ipykernel jupyterlab nbconvert nbformat
```

### 1.8 Troubleshooting

| Problem | What to do |
|---|---|
| `uv: command not found` | Open a new terminal, or add `~/.local/bin` to `PATH` (§1.2) |
| `uv sync` picks a wrong Python | `uv python install 3.12`, then `uv sync --python 3.12` |
| Behind a proxy or offline mirror | Set `HTTPS_PROXY`, or `UV_INDEX_URL` for a package mirror |
| `highspy` or `clarabel` has no wheel for the platform | Use Python 3.12 on a 64-bit system; both publish wheels for macOS arm64/x86-64, Linux and Windows |
| The Yahoo download fails or is rate-limited | Run `scripts/00_download.py` again: files already downloaded are kept, the others are retried |
| Jupyter does not show the kernel | Run the command of §1.6 again, then restart JupyterLab |
| A test is skipped with "frozen panel missing" | Build the data first (§2) |

---

## 2. Data

Two steps, run once:

```bash
uv run python scripts/00_download.py     # internet: Yahoo Finance, Federal Reserve, Kenneth French library
uv run python scripts/01_panel.py        # builds data/processed/panel.parquet and calendar.parquet
```

The download freezes every raw file under `data/raw/` with its SHA-256 in `data/raw/MANIFEST.json`;
only ticker symbols and public URLs are sent. The raw files are not in git (Yahoo's terms do not
allow redistribution), only the manifest. Yahoo rewrites adjusted closes after dividends, so a new
download has the same rows but may not reproduce the hashes; the notebook lists the files whose
hash changed. To reproduce the results exactly, use the archived `data/raw/` folder of the
submission instead of a new download.

Sources, processing and the list of extreme daily returns: `data/NOTES.md`.

**The test-period vault.** The panel on disk covers 2007–2026, but every computation loads it
truncated at 2019-12-31 unless it is explicitly the test run (`allow_test=True`); loading a later
date by mistake raises `VaultError`. The test period is used once, after every setting has been
selected on validation and frozen (§3.3).

---

## 3. Run the workflow

### 3.1 With the notebook (recommended)

`notebooks/run_project.ipynb` reproduces the final report. Part A computes every experiment. Part B
rebuilds the report from the results, in the order of its sections: Tables 1–10, Figures 1–5, a comparison of
every table with the submitted one, and the PDF.

**It never overwrites `results/`.** Each run creates a new folder named with its start time and writes
everything there:

```
runs/2026-12-29_15-30-00/
  run_info.json                 mode, code version, package versions
  steps.json                    finished steps and their time
  selected.json                 settings selected by this run
  RESEARCH_LOG.md               ledger of this run
  e0/ e1/ ... e4/ grids/        raw results (under quick/ in quick mode; none in report mode)
  tables/  figures/             CSV tables; extra figures
  report/                       main.tex, tables/, figures/ and main.pdf of this run
```

Set the flags in the second cell:

| Flag | Meaning |
|---|---|
| `MODE = "quick"` | Smoke run: a few dates and 26 weeks per backtest, with the submitted settings. About 3 minutes. Its numbers are not those of the report |
| `MODE = "full"` | Recomputes everything on validation and selects every setting again. 1 h 26 min with 6 processes on the test machine |
| `MODE = "report"` | Computes nothing: rebuilds the report from the raw results saved in `results/`. They are not in git, so this needs the archive of the project. Under a minute |
| `RUN_TEST` | Full mode only: also replays the test period, needed for the second half of Table 10 and of Figure 5 and for the PDF (§3.3) |
| `PROCESSES` | Worker processes for independent dates and backtests (default 4) |
| `RUN_NAME` | `None` for a new folder; the name of a folder in `runs/` to continue an interrupted run (finished steps are skipped) |

**To reproduce the whole report:** `MODE = "full"` and `RUN_TEST = True`.

To run it without opening Jupyter (the executed copy also goes to `runs/`):

```bash
uv run jupyter nbconvert --to notebook --execute notebooks/run_project.ipynb \
    --ExecutePreprocessor.timeout=-1 --ExecutePreprocessor.kernel_name=spmm \
    --output-dir runs --output "run_project_$(date +%Y-%m-%d_%H-%M-%S)"
```

The redirection is in `scripts/run_folder.py`, outside `src/`, so the code version of the submitted
results does not change.

### 3.2 With the scripts

The same steps as scripts. **Unlike the notebook, the scripts write to `results/`** (and stop once
`results/selected.json` is frozen). Each accepts `--quick` and `--processes N` (see `--help`):

| Order | Script | Step | Selects |
|---|---|---|---|
| 1 | `scripts/00_download.py` | download and freeze the data (internet) | |
| 2 | `scripts/01_panel.py` | daily panel and calendar | |
| 3 | `scripts/02_signals.py` | scores, sleeves, IC, alpha; Tables 1–2 | |
| 4 | `scripts/10_e0.py` | E0: kernel bandwidth b and half-life tau | b, tau |
| 5 | `scripts/11_e2a.py` | E2a: sample size of the two-stage model | N |
| 6 | `scripts/12_e1.py` | E1: chance constraint, Forms A and B | form, admissible eps |
| 7 | `scripts/13_e2c.py` | E2c: risk aversion, with and without recourse | lambda |
| 8 | `scripts/14_e2b_e2d.py` | E2b: VSS and EVPI; E2d: VSS against fund size | |
| 9 | `scripts/15_grids.py` | B3 and CC validation grids | lambda_mv, eps |
| 10 | `scripts/20_e3b.py` | E3b: value of stages | H, lambda_ms |
| 11 | `scripts/21_e3a_e3c.py` | E3a: extensive form, PH, SDDP (farmer check first); E3c: tree quality | |
| 12 | `scripts/40_e4.py` | E4 on validation: the seven methods | |
| 13 | `scripts/30_select.py` | freeze `results/selected.json` with the code version | |
| 14 | `scripts/40_e4.py --unlock-test --skip-validation` | **the single test run** | |
| 15 | `scripts/50_e5.py` | E5 (optional): robustness, never used for selection | |
| 16 | `scripts/90_report.py` | every table and figure, from `results/` alone | |
| 17 | `scripts/91_report_tables.py` | the report's table bodies, `reports/tables/*.tex` | |
| 18 | `scripts/92_report_figures.py` | the report's figures, `reports/figures/*.pdf` | |

`bash scripts/run_all.sh` runs steps 3–13 and 16 in order (`bash scripts/run_all.sh --quick` for
the smoke run). It never runs the test period.

### 3.3 The test run

1. Run every validation step in full (not `--quick`).
2. `uv run python scripts/30_select.py` writes `"frozen": true` and the code version (a SHA-256 of
   `src/` and `config.yaml`) into `results/selected.json`. No experiment can change it afterwards.
3. `uv run python scripts/40_e4.py --unlock-test --skip-validation` runs the test period once. It
   refuses to start if the settings are not frozen, if the code changed since freezing, if a
   validation run is a quick run, or if the test run was already done.

This run was done once, on 29 December 2026. In the notebook, `RUN_TEST = True` replays it in the run
folder, and only if that run selected exactly the submitted settings: a replay, not a second test.

### 3.4 The research log

Every validation backtest writes one line to `RESEARCH_LOG.md` before it starts and one line with
its score after it ends (spec 15). The file is append-only and records the number of trials behind
each selected value. Lines tagged `quick` are smoke runs.

---

## 4. Tables and figures

`scripts/90_report.py` writes each table as CSV and LaTeX under
`results/tables/` and each figure as PDF and PNG under `results/figures/`.

| Output | Content | Produced from | Script |
|---|---|---|---|
| Table 1 `table1_instruments` | the 30 instruments, first date, costs | data | `02_signals.py` |
| Table 2 `table2_sleeves` | the five sleeves at 10% volatility | signals | `02_signals.py` |
| Table 3 `table3_chance` | chance constraint on the 24 dates | `results/e1/` | `12_e1.py` |
| Table 4 `table4_saa` | sample size: in-sample value, gap, time by N | `results/e2a/` | `11_e2a.py` |
| Table 5 `table5_vss`, `table5b_vss_size` | VSS and EVPI; against fund size | `results/e2b/`, `results/e2d/` | `14_e2b_e2d.py` |
| Table 6 `table6_*` | the selection of each setting on validation | `results/e0/`, `e2c/`, `grids/`, `e3b/` | 10, 13, 15, 20 |
| Table 7 `table7_algorithms` | extensive form, PH and SDDP: iterations, time, gap | `results/e3a/` | `21_e3a_e3c.py` |
| Table 8 `table8_validation`, `table8_test` | final comparison of the seven methods | `results/e4/` | `40_e4.py` |
| Figure 1 `figure1_saa` | optimality gap and time against N | `results/e2a/` | `11_e2a.py` |
| Figure 2 `figure2_risk` | return and risk against lambda, recourse and static | `results/e2c/` | `13_e2c.py` |
| Figure 3 `figure3_algorithms` | convergence of PH and SDDP | `results/e3a/` | `21_e3a_e3c.py` |
| Figure 4 `figure4_trees` | stability of the root decision across trees | `results/e3c/` | `21_e3a_e3c.py` |
| Figure 5 `figure5_nav` | NAV of the seven methods | `results/e4/` | `40_e4.py` |
| `figure_drawdowns`, `figure_vss`, `figure_timing` | drawdowns; weekly VSS; solve times | `results/e4/`, `e2b/`, `e3a/` | as above |

Then `uv run python scripts/90_report.py` rebuilds them all.

### 4.1 The final report

`reports/` is the LaTeX source of the final report, ready to upload to Overleaf (main document
`reports/main.tex`, pdfLaTeX + BibTeX). After `90_report.py`, `scripts/91_report_tables.py` writes
the table bodies (`reports/tables/*.tex`) from `results/tables/*.csv`, so no number is typed by hand,
and `scripts/92_report_figures.py` writes the five figures (`reports/figures/*.pdf`). These two scripts
are outside `src/` on purpose: they do not change the code version frozen before the test run. The
report numbers its tables in reading order:

| Report | Source | Script |
|---|---|---|
| Table 1 (instruments), Table 3 (the seven methods) | written in `main.tex` | |
| Table 2 | `table2_sleeves.csv` | `02_signals.py` |
| Table 4 | `table3_chance.csv` | `12_e1.py` |
| Table 5 | `table4_saa.csv` | `11_e2a.py` |
| Table 6 | `table5_vss.csv`, `table5b_vss_size.csv` | `14_e2b_e2d.py` |
| Table 7 | `table6_lambda.csv` | `13_e2c.py` |
| Table 8 | `table7_algorithms.csv` | `21_e3a_e3c.py` |
| Table 9 | `table6_H.csv` | `20_e3b.py` |
| Table 10 | `table8_validation.csv`, `table8_test.csv` | `40_e4.py` |
| Figures 1–5 | as in the table above | the same scripts, then `92_report_figures.py` |

---

## 5. Tests and code quality

```bash
uv run pytest                     # all 115 tests, about 30 s
uv run pytest -m "not slow"       # skip the three slow checks (about 3 s)
uv run pytest -m "not data"       # only the tests that need no data
uv run ruff check src tests scripts && uv run ruff format --check src tests scripts
```

Markers: `data` tests need the panel of §2 and are skipped without it; `slow` tests take several
seconds (the no-look-ahead check solves every method on five random weeks with the data cut at the
decision day). The tests hold the golden cases of every spec (hand-computed values: accounting,
costs, limits, the chance-constrained and two-stage toys, the multistage toy, the farmer problem by
extensive form, progressive hedging and SDDP, scenario recursion, kernel weights, ranks, risk
budgets) and the honesty checks: no look-ahead, truncation invariance, reconciliation of the daily
accounting, determinism, the vault, the ledger and the frozen settings.

---

## 6. Reproducibility

- **Versions.** `uv.lock` pins every package; `pyproject.toml` pins Python 3.12.
- **Seeds.** Every random stream is drawn from a seed made of the first 8 bytes of SHA-256 of its
  labels (base 6512 from `config.yaml`, date, experiment, replication), so results do not depend
  on the order of execution or the number of processes. Python's built-in `hash` is not used.
- **Solvers.** One thread per solver (HiGHS dual simplex, Clarabel), several processes; runs are
  deterministic (checked by a test).
- **Parameters.** Every number used by the models is in `config.yaml`, with its source; a test
  checks that the main constants are not typed anywhere else in `src/`.
- **Code version.** The research log and `results/selected.json` record a SHA-256 of `src/` and
  `config.yaml`.
- **Data.** Frozen once, with hashes (§2).

---

## 7. Repository layout

```
config.yaml           every parameter, with its source
src/spmm/             the package (see CODE_STRUCTURE.md)
scripts/              one thin script per step (§3.2)
notebooks/            run_project.ipynb, which reproduces the report
runs/                 one timestamped folder per run of the notebook (not in git)
tests/                pytest suite
data/static/          hand-written tables (futures terms, ETF costs, Bank of Japan rate)
data/raw/MANIFEST.json  hashes of the frozen raw files (the files themselves are not in git)
data/NOTES.md         data sources, processing and extreme returns
results/              experiment outputs (raw results are not in git; tables and figures are)
RESEARCH_LOG.md       append-only ledger of validation trials
memory.md, progress.md, CODE_STRUCTURE.md   project context, status and code map
```

The design memos (`docs/specs/`) and the interim report are kept outside git.

## 8. Use of AI tools

The code was written with Claude Code (Anthropic) under the author's direction; the tasks, tool
versions and checks are listed in `progress.md` §6, which is the source of the declaration in the
report.
