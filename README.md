# Stochastic programming for a multi-strategy, multi-asset portfolio

Final project of IFT6512 *Programmation stochastique* (Université de Montréal, Autumn 2026).

A fund of $100 million holds 30 instruments: US sector, country and commodity ETFs, and futures on two
stock indexes and four US Treasuries. Five trading rules, called *sleeves* (BETA, TREND, CARRY, COUNTRY,
SECTOR), say which instruments look attractive. Every week the fund decides what to buy and sell under
24 risk limits, and after a bad week it can be forced to sell. The question of the project:
**do stochastic programs take this weekly decision better than simple methods?**

| Stochastic program | Idea | Solved as |
|---|---|---|
| Model 1, chance constraint | a limit may be broken next week with a probability of at most ε | MILP, or an LP approximation with CVaR |
| Model 2, two stages | today's book, then the forced trades of next week in each scenario; penalty λ on the CVaR | LP |
| Model 3, multistage | money moved between the five sleeves and cash over several weeks | extensive form, progressive hedging, SDDP |

Seven methods are compared in a weekly backtest with trading costs. Every setting is chosen on 2013–2019;
the settings are then frozen and tested on 2020–2026.

| Three simple methods | Four stochastic programs |
|---|---|
| **B1** equal-risk rule (no optimization) | **CC** chance-constrained model (Model 1) |
| **B2** mean-value model (Model 2 with one average scenario) | **SP** risk-neutral two-stage model (Model 2, λ = 0) |
| **B3** mean–variance model | **SP-CVaR** two-stage model with CVaR (Model 2, λ > 0) |
| | **SP-MS** two-stage model guided by the multistage model (Models 2 and 3) |

**Main results**

- If the model only cares about the average gain, many scenarios are worth almost nothing more than their
  average: the value of the stochastic solution (VSS) is close to zero, because forced sales are cheap. With a
  CVaR term it is about 15 bp of the fund per week, in the model's own objective.
- The methods that take next week's risk into account (B3, CC, SP-CVaR, SP-MS) start 0% to 6.5% of the
  test weeks above a risk limit, against 36% to 48% for the others (B1, B2, SP).
- Planning several weeks ahead (SP-MS) gave no reliable gain: its result changes with the random draw of the
  scenario tree, and the model leaves out the trading costs inside the sleeves. SDDP solves this model in under
  3 seconds; progressive hedging with the adaptive penalty can stop far from the optimum when the CVaR is penalized
  (with the rule as coded and with the rule exactly as published).
- Only one method of seven earned more than cash in 2013–2019 (B3), and two in 2020–2026 (CC and B3). CC gave
  the best test result, 8.6% per year, but one path of seven years is not a proof.

![NAV of the seven methods, 2013-2026](results/figures/figure5_nav.png)

**Status.** Complete. The validation, the freeze and the test run were done on 29 December 2026.

| Document | Content |
|---|---|
| `reports/main.tex` | the final report (LaTeX source, ready for Overleaf) |
| this file | how to install, run and check the project; which script makes each table and figure |
| [CODE_STRUCTURE.md](CODE_STRUCTURE.md) | how the code is organised; which function implements each equation; what each experiment does |
| [data/NOTES.md](data/NOTES.md) | data sources and processing |
| [memory.md](memory.md), [progress.md](progress.md) | working notes: decisions taken, log of the work, use of AI tools |

---

## 1. Quick start

You need [uv](https://docs.astral.sh/uv/) (Section 3) and an internet connection.

```bash
git clone https://github.com/weyoweyo/IFT6512-Projet-Final.git
cd IFT6512-Projet-Final
uv sync                               # installs Python 3.12 and the exact package versions in .venv/
uv run pytest -m "not data"           # 92 tests that need no data, a few seconds
```

If you have the archive of the project (Section 2), copy its `data/raw/` folder here now: it holds the exact
data of the report. If not, the notebook downloads the data itself. Then:

```bash
uv run python -m ipykernel install --user --name spmm --display-name "Python 3.12 (spmm)"
uv run jupyter lab notebooks/run_project.ipynb
```

and run all cells. With the flag `MODE = "quick"`, already set in the second cell, this checks the whole
workflow in about 4 minutes. To recompute the whole report, see Section 5.

---

## 2. What is in git, and what is not

The *archive* is the complete project folder submitted with the report. It also holds the files that are not
in git, because they are large or because Yahoo's terms do not allow publishing them.

| Content | Folder | In git | In the archive |
|---|---|---|---|
| code, tests, notebook, parameters, source of the report | `src/`, `tests/`, `scripts/`, `notebooks/`, `config.yaml`, `reports/` | yes | yes |
| tables and figures | `results/tables/`, `results/figures/`, `reports/tables/`, `reports/figures/` | yes | yes |
| frozen settings and research log | `results/selected.json`, `RESEARCH_LOG.md` | yes | yes |
| raw data (33 MB) | `data/raw/` | only the list of file hashes, `MANIFEST.json` | yes |
| prepared data (17 MB) | `data/processed/` | no: rebuilt from the raw data in a few seconds | yes |
| raw results of every experiment (28 MB) | `results/` | no | yes |
| runs of the notebook | `runs/` | no | optional |

| With | you can |
|---|---|
| the clone alone | run the 92 tests that need no data, rebuild the table bodies of the report (script 91), compile the PDF |
| + the data (archive or download) | run all 116 tests, and the notebook in quick and full mode |
| + the raw results of the archive | rebuild every table, figure and number without computing again (notebook with `MODE = "report"`; scripts 90, 92 and 93) |

---

## 3. Installation

**System.** macOS 12 or later, or Linux with glibc 2.28 or later (for example Debian 10 or Ubuntu 20.04). Tested
only on macOS 26.6 (Apple M4, 8 cores, 16 GB) with uv 0.11.28 and Python 3.12.13. Windows has not been tested: the
Python code and the notebook should run, but `scripts/run_all.sh` needs bash. Disk: about 1 GB (environment
0.7 GB, data and results 0.1 GB).

**Install uv**, with one of:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh     # macOS or Linux, installs into ~/.local/bin
brew install uv                                     # macOS with Homebrew
pipx install uv                                     # any system with pipx
```

Open a new terminal and check with `uv --version`.

**Install the project.** `uv sync`, run in the project folder, does three things: it downloads Python 3.12 if the
machine has none (into uv's own folder, `~/.local/share/uv/python`), creates `.venv/`, and installs the exact
versions of `uv.lock` with the package `spmm` in editable mode. After that, `uv run <command>` runs any command in
this environment. To activate it instead: `source .venv/bin/activate`.

| Package | Version | Used for |
|---|---|---|
| numpy, scipy, pandas, pyarrow | 2.6.0, 1.18.1, 3.1.2, 27.0.0 | arrays, statistics, tables, parquet files |
| highspy | 1.16.1 | HiGHS: every LP and MILP |
| clarabel | 0.11.1 | QPs: the mean–variance model and progressive hedging |
| matplotlib, pyyaml | 3.11.2, 6.0.5 | figures, `config.yaml` |
| yfinance, requests | 1.9.0, 2.34.2 | the data download only |
| pytest, scikit-learn, ruff | 9.2.0, 1.10.0, 0.17.8 | tests (scikit-learn is the reference in one test) and code style |
| jupyterlab, ipykernel, nbconvert | 4.7.0, 7.4.0, 7.18.0 | the notebook |

`uv sync --no-dev` leaves out the last two rows (then use `uv run --no-dev`, or uv installs them again).

**Jupyter.** The command `ipykernel install` of Section 1 registers the environment as the kernel
*Python 3.12 (spmm)*. In Visual Studio Code you can also choose the interpreter `.venv/bin/python`. To remove the
kernel: `uv run jupyter kernelspec uninstall spmm`.

**PDF of the report** (optional). With [Tectonic](https://tectonic-typesetting.github.io/) (`brew install tectonic`;
it downloads its LaTeX packages at the first use):

```bash
cd reports && tectonic -X compile main.tex
```

`latexmk -pdf main.tex` with a full LaTeX installation, or Overleaf (upload the folder `reports/`, main document
`main.tex`), work too.

**Without uv.** The versions are then not pinned, so the results may differ slightly:

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e . pytest scikit-learn ruff ipykernel jupyterlab nbconvert nbformat
```

---

## 4. Data

| Data | Source |
|---|---|
| Daily prices, dividends and volume of the 30 instruments and of four helper series (SPY, EWJ, oil and gas futures), and the VIX | Yahoo Finance |
| Monthly Treasury-bill rate | Kenneth French Data Library |
| Zero-coupon yield curve | Federal Reserve |
| Futures terms, ETF costs, Bank of Japan rate | typed by hand in `data/static/` (some values from memory, not checked: `memory.md` §7) |

```bash
uv run python scripts/00_download.py     # internet: 37 files into data/raw/; files already there are kept
uv run python scripts/01_panel.py        # data/processed/: daily panel and calendar (removes older saved signals)
```

The notebook runs both steps by itself when the files are missing. Only ticker symbols and public addresses are
sent. `data/raw/MANIFEST.json` holds the SHA-256 hash of each file.

**A new download is not identical to the submitted data.** Yahoo recalculates its adjusted prices after each
dividend, and the two public files are updated, so the hashes change and the results can differ slightly. The
download then rewrites the manifest: `git diff data/raw/MANIFEST.json` shows which files changed. For the exact
numbers of the report, use the `data/raw/` folder of the archive.

**The test period is locked.** The panel covers 1995–2026, but the code loads it cut at 31 December 2019, except in
the test run. Asking for a backtest of the test period by mistake raises a `VaultError`; a date after 2019 is simply
not found (`KeyError`).

**Known flaws.** Two contract changes of the bond futures were not repaired (2013 and 2015), the Bank of Japan
rate stops in January 2025, and one price of the 2-year future is doubtful (28 December 2023, test period). They were
found after the test run, so the data were left unchanged and the effect was
measured: at most 2.5% of the fund's value over seven years. The ranking of the methods by Sharpe ratio does not
change; by net return, CC and B1 exchange places 2 and 3. Details, and the list of extreme daily returns:
[data/NOTES.md](data/NOTES.md).

---

## 5. Reproduce the report

### 5.1 With the notebook (recommended)

`notebooks/run_project.ipynb` has two parts. Part A computes every experiment. Part B rebuilds the report from the
results, in the order of its sections: Tables 1–10, Figures 1–5, the numbers quoted in the sentences, a comparison
with the submitted numbers, and the PDF.

**It never changes `results/`.** Each run creates a new folder named with its start time:

```
runs/2026-12-29_15-30-00/
  run_info.json              mode, code version, package versions
  steps.json                 finished steps and their times
  selected.json              settings selected by this run
  RESEARCH_LOG.md            log of the backtests of this run
  e0/ e1/ e2a/ ... e4/       raw results (in quick/ for a quick run, none in report mode)
  tables/  figures/          tables as CSV; extra figures
  report/                    main.tex, tables/, figures/ and main.pdf of this run
```

The `report/` folder of a run holds the text of the report as it was when the run was made. The submitted report is
`reports/main.tex` and the PDF handed in.

Set the flags in the second cell:

| Flag | Meaning |
|---|---|
| `MODE = "quick"` | Checks that everything runs: a few dates and 26 weeks per backtest, with the submitted settings. About 4 minutes. Its numbers are **not** those of the report |
| `MODE = "full"` | Computes everything on 2007–2019 and selects every setting again. About 2 hours with 6 processes on the test machine |
| `MODE = "report"` | Computes no experiment: rebuilds the report from the raw results in `results/` (archive only). Less than 1 minute |
| `RUN_TEST = True` | Full mode only: also replays 2020–2026, 8 minutes more. Needed for the test half of Table 10, for Figure 5 after 2019 and for the PDF (Section 5.3) |
| `PROCESSES` | Number of worker processes (default 4; the time of the full mode is for 6). The replay of the test period always uses 4 |
| `RUN_NAME` | `None` for a new folder. The name of a folder in `runs/` continues that run and skips its finished steps |

**To reproduce the whole report:** `MODE = "full"`, `RUN_TEST = True`, then run all cells.

Without opening Jupyter (this runs the flags saved in the notebook, and needs the kernel of Section 1):

```bash
uv run jupyter nbconvert --to notebook --execute notebooks/run_project.ipynb \
    --ExecutePreprocessor.timeout=-1 --ExecutePreprocessor.kernel_name=spmm \
    --output-dir runs --output "run_project_$(date +%Y-%m-%d_%H-%M-%S)"
```

The executed notebook is saved as `runs/run_project_<date>_<time>.ipynb`, next to the folder of the run. (In the run
folders of the archive it was moved inside, as `run_project.ipynb`.)

### 5.2 With the scripts

The submitted results were made with these scripts. The table gives the order of a new run; steps 12, 12b and 14 were in
fact run after step 16 (see below the table). **Steps 3 to 16 write to `results/`, so do not run
them in the submitted folder:** the settings are frozen there, and the scripts that select a setting (10 to 13, 15
and 20) stop with an error after writing their files. To run them, work in a second copy of the project, with the
data, from which you have deleted `results/selected.json`. There, `bash scripts/run_all.sh` runs steps 3 to 15 and 17
with the 4 processes of `config.yaml` (its only option is `--quick`; in the submitted folder it stops at once, before
it writes anything); for another number of processes, run the scripts
one by one with `--processes N`.

Steps 17 to 20 only rebuild the tables, the figures and the quoted numbers from the saved raw results. They can be
run in the submitted folder. Steps 17, 19 and 20 need the raw results (archive only: they are not in git); step 18
also works in a clone. The tables and `text_numbers.csv` come out identical. Steps 17 and 19 write the figures again:
each PDF file gets a new creation date, so git shows the PDF files of `results/figures/` and `reports/figures/` as
changed although the pictures are the same.

| Order | Script | What it does | Selects | Time |
|---|---|---|---|---|
| 1 | `00_download.py` | downloads the data (internet) | | seconds |
| 2 | `01_panel.py` | builds the daily panel and the calendar | | seconds |
| 3 | `02_signals.py` | scores, sleeves, forecast | | seconds |
| 4 | `10_e0.py` | E0: how to weight the past weeks | b, τ | seconds |
| 5 | `11_e2a.py` | E2a: number of scenarios of the two-stage model | N | 30 min |
| 6 | `12_e1.py` | E1: chance constraint, exact form and approximation | form, allowed ε | 0.5 min |
| 7 | `13_e2c.py` | E2c: weight of the CVaR, with and without planned forced trades | λ | 1.5 min |
| 8 | `14_e2b_e2d.py` | E2b: VSS and EVPI; E2d: the same for larger funds | | 1.5 min |
| 9 | `15_grids.py` | settings of the mean–variance and the chance-constrained models | λ_mv, ε | 18 min |
| 10 | `20_e3b.py` | E3b: number of stages | H, λ_ms | 5.5 min |
| 11 | `21_e3a_e3c.py` | farmer problem; E3a: extensive form, progressive hedging, SDDP; E3c: tree quality | | 20 min |
| 12 | `22_e3a_lambda0.py` | E3a again without the CVaR term (a check added at the final review) | | 15 min |
| 12b | `24_ph_published_rule.py` | the adaptive runs of E3a again, with the rule exactly as published, with and without the CVaR term (a check added at the second final review) | | 4.5 min |
| 13 | `40_e4.py` | E4 on 2013–2019: the seven methods | | 7.5 min |
| 14 | `23_random_draws.py` | the same validation with four other random draws; trees at the setting of SP-MS; costs that Model 3 leaves out (checks added at the final review) | | 17 min |
| 15 | `30_select.py` | freezes the settings with the version of the code | | seconds |
| 16 | `40_e4.py --unlock-test --skip-validation` | E4 on 2020–2026: **the test run** (Section 5.3) | | 8 min |
| 17 | `90_report.py` | every table and figure in `results/` | | seconds |
| 18 | `91_report_tables.py` | table bodies of the report, `reports/tables/*.tex` | | seconds |
| 19 | `92_report_figures.py` | figures of the report, `reports/figures/*.pdf` | | seconds |
| 20 | `93_report_numbers.py` | numbers quoted in the sentences, `reports/tables/text_numbers.csv` | | 0.5 min |

Times are for the test machine with 6 processes, except step 16, which always uses 4. Steps 12, 12b and 14 use validation
dates only, select nothing and were added after the test run. `50_e5.py` (E5, robustness) is optional, was not run and is
not in the report. Its option `--with-test` is closed (the script stops with a message): the test period was run once.

Options: scripts 10 to 24, 40 and 50 accept `--quick` (small run into `results/quick/`, selects nothing) and
`--processes N`; `21_e3a_e3c.py --only e3a` or `--only e3c` runs one part; `00_download.py --force` downloads
again; `02_signals.py --rebuild` ignores the saved signals; `90_report.py --quick` reads `results/quick/`.

### 5.3 The test period

The years 2020–2026 were kept aside until every setting was chosen.

1. `30_select.py` writes `"frozen": true` and the code version (a hash of `src/` and `config.yaml`) into
   `results/selected.json`. From then on, no experiment can change a setting.
2. `40_e4.py --unlock-test --skip-validation` runs the test. It refuses to start if the settings are not frozen, if
   the code has changed since the freeze, if a validation run is missing or was a quick run, or if the test was
   already done.

**What happened** (29 December 2026). The first attempt stopped on SP-MS because of a programming error (decision I22
in `progress.md`). The error was fixed without changing any setting, the settings were frozen again with the
corrected code (14:49 UTC), and the test ran to the end (14:57 UTC). The six other methods gave exactly the same
results in both attempts. Later the same day the whole study was replayed once in a new folder with the notebook, to
check that it reproduces. **Do not run the test again to try other settings:** it would no longer be a test.

In the notebook, `RUN_TEST = True` is such a replay. It starts only if the code is the submitted version and if the
run has selected exactly the submitted settings.

### 5.4 The research log

`RESEARCH_LOG.md` gets one line before each validation backtest of a full book and one line with its score after it,
so that the number of trials behind each choice is known. Nothing is deleted from it. It holds the 27 backtests that
chose the settings and compared the methods, 20 later ones with the tag `draws` (step 14), and small test runs with the
tag `quick`. Not in it:

- the simulations of the five sleeves alone (E3b: 16 settings, all in `results/e3b/`; step 14: 15 runs, all in
  `results/draws/`);
- the experiments that solve single weeks without a backtest (E1, E2a, E2b, E2d, E3a, E3c, and the tree test of step 14);
- the losses of the 16 pairs (b, τ) of E0, all measured on the same run of B1 (`results/e0/tickloss.csv`).

---

## 6. Where each table, figure and number comes from

The files in `results/tables/` keep an older numbering; the report numbers its tables in reading order. E0 to E4 are
the codes of the experiments, explained in [CODE_STRUCTURE.md](CODE_STRUCTURE.md).

| Report | Content | File in `results/tables/` | Experiment | Script |
|---|---|---|---|---|
| Table 1 | the 30 instruments, by type | typed in `main.tex` (full list: `table1_instruments`) | | `02_signals.py` |
| Table 2 | the five sleeves alone | `table2_sleeves` | | `02_signals.py` |
| Table 3 | the seven methods | typed in `main.tex` | | |
| Table 4 | chance constraint on 24 dates | `table3_chance` | E1 | `12_e1.py` |
| Table 5 | number of scenarios | `table4_saa` | E2a | `11_e2a.py` |
| Table 6 | VSS and EVPI; larger funds | `table5_vss`, `table5b_vss_size` | E2b, E2d | `14_e2b_e2d.py` |
| Table 7 | weight of the CVaR | `table6_lambda` | E2c | `13_e2c.py` |
| Table 8 | algorithms for the multistage model | `table7_algorithms` | E3a | `21_e3a_e3c.py` |
| Table 9 | more stages | `table6_H` | E3b | `20_e3b.py` |
| Table 10 | final comparison of the seven methods | `table8_validation`, `table8_test` | E4 | `40_e4.py` |
| Figure 1 | gap to the optimum against the number of scenarios | | E2a | `11_e2a.py` |
| Figure 2 | return against risk for each λ | | E2c | `13_e2c.py` |
| Figure 3 | convergence of progressive hedging and SDDP | | E3a | `21_e3a_e3c.py` |
| Figure 4 | leverage asked by 20 random trees per date, at two settings | | E3c, draws | `21_e3a_e3c.py`, `23_random_draws.py` |
| Figure 5 | NAV of the seven methods | | E4 | `40_e4.py` |
| Section 5.1 | chosen settings | `table6_b_tau`, `table6_eps`, `table6_lambda_mv`; Tables 4, 5, 7 and 9 | E0, E1, E2a, E2c, E3b, grids | 10 to 13, 15, 20 |
| Section 5.6 | the algorithms without the CVaR term | `results/e3a_lambda0/summary.csv` | E3a | `22_e3a_lambda0.py` |
| Section 5.6 | progressive hedging with the adaptive rule as published | `results/e3a_published_rule/summary.csv` | E3a | `24_ph_published_rule.py` |
| Sections 5.7, 5.8 | other random draws, thin trees, costs inside the sleeves | `results/draws/*.csv` | draws | `23_random_draws.py` |
| sentences | the numbers quoted in the text that come from the results | `reports/tables/text_numbers.csv` | all | `93_report_numbers.py` |

How the files are built:

```
raw results (results/e0 ... e4, draws) ─┬─► 90_report.py ─► results/tables/*.csv ─► 91_report_tables.py ─► reports/tables/*.tex
                                        ├─► 92_report_figures.py ─► reports/figures/*.pdf
                                        └─► 93_report_numbers.py ─► reports/tables/text_numbers.csv
```

Scripts 90 and 93 also read the prepared data. So the numbers of Tables 2 and 4 to 10 are never typed by hand. The numbers inside the sentences of `main.tex` are
typed, then checked against `text_numbers.csv` and the tables.

---

## 7. Tests

```bash
uv run pytest                     # all 116 tests, about 40 seconds (needs the data)
uv run pytest -m "not slow"       # without the three slow ones, about 5 seconds
uv run pytest -m "not data"       # the 92 tests that need no data
uv run ruff check src tests scripts && uv run ruff format --check src tests scripts
```

- **Formulas.** Hand-computed cases for the accounting, the costs, the limits, the scenarios, the scores, and the
  chance-constrained, two-stage and multistage models; the farmer problem of Birge and Louveaux by the extensive
  form, progressive hedging and SDDP.
- **Honesty of the backtest.** No method sees the future (every method is solved again with the later data removed),
  the daily accounts add up to the NAV, two runs give the same result, the test period stays locked, and the settings
  cannot change after the freeze.

Without the data, the 24 tests marked `data` are skipped. The tests never write to `results/` or to `RESEARCH_LOG.md`.

---

## 8. Reproducibility and its limits

**What is fixed.** The package versions (`uv.lock`); the parameters, with their sources (`config.yaml`); the data
(hashes); the random draws (each seed is built from the date, the experiment and the replication, so the order of the
computations and the number of processes do not matter); one thread per solver; the version of the code
(`8f17b30aafa2`, a hash of `src/` and `config.yaml`, recorded with the frozen settings).

**What was checked.** The full study was run a second time with the notebook on 29 December 2026. The 10 settings, the
1,225 numbers of the 14 CSV tables and the raw files are equal to the submitted ones. Only the computing times differ.
The three checks added later (steps 12, 12b and 14) were then computed with the notebook in a copy of that run: their raw
files are equal too, and so are the numbers quoted in the sentences. One quoted number is not computed again by the notebook:
"239 of the 240 trees" (Section 5.7) comes from an earlier run of E3c, kept in `results/e3c_lam_ms_0.05/`.

**What to expect elsewhere**

- With other random numbers (another base seed), SP-CVaR and SP-MS change a lot; B2, CC and SP hardly move (step 14;
  report, Section 5.8).
- This second run used the same machine. On another processor or system, a solver can return another solution of the
  same value, so small differences are possible.
- Three rules depend on speed: E2a wants a solve time below 10 seconds, E1 wants a median time below 20 seconds for the
  exact form, and the MILP of CC stops after 60 seconds in the backtest. A much slower machine could select other
  settings.
- With a new download of the data, the results can differ slightly (Section 4).
- The lines of the validation runs in `RESEARCH_LOG.md` carry an older code version (`0389639ebb26`). Later changes (the
  tree-quality test E3c, the title of one figure, the error fixed during the test run) gave the frozen version. The
  second full run used the frozen version from start to end and gave the same numbers.

---

## 9. Folders

```
config.yaml               every parameter of the models and experiments, with its source
config_commented.yaml     the same values with a longer explanation of each one; for reading only, no program uses it
src/spmm/                 the Python package (explained in CODE_STRUCTURE.md)
scripts/                  one script per step (Section 5.2), and two helpers of the notebook
notebooks/                run_project.ipynb, which reproduces the report
tests/                    the test suite
data/raw/                 the frozen downloads (in git: only their hashes)
data/processed/           the prepared data (not in git)
data/static/              small tables typed by hand
data/NOTES.md             notes on the data
results/                  the submitted results (in git: tables, figures and selected.json)
runs/                     one folder per run of the notebook (not in git)
reports/                  the final report: main.tex, references.bib, tables/, figures/
app/                      the demo app (Section 13); it reads the study and changes nothing in it
RESEARCH_LOG.md           log of the validation backtests
pyproject.toml, uv.lock   the project definition and the exact package versions
memory.md, progress.md    working notes
```

---

## 10. Words used in the code and in the notes

| Word | Meaning |
|---|---|
| sleeve; score; α | one of the five trading rules; its opinion on an instrument, from −2 to 2; the forecast of next week's excess return |
| book; NAV; bp | all the positions of the fund, as shares of its money; the money of the fund; 0.01% |
| calm, stress | a decision day with a VIX below 25; at 25 or above |
| pool; sample | all the scenarios of a week (1,372 to 3,129 in 2013–2019); the N scenarios drawn from it. *Mean-matched*: shifted so that its mean is exactly α |
| recourse, forced trades | the trades of next week that bring the book back inside the limits |
| RP; EEV; WS | cost of the two-stage model; cost of planning for the average scenario; cost with perfect information |
| VSS; EVPI | EEV − RP, the value of the stochastic solution; RP − WS, the expected value of perfect information |
| EF; PH; SDDP | extensive form (one large LP); progressive hedging; stochastic dual dynamic programming |
| burn-in; validation; test | decisions of 2 May 2007 to 26 December 2012 (296); of 2 January 2013 to 24 December 2019 (365); of 31 December 2019 to 21 October 2026 (356) |
| vault | the lock that keeps the test period out of every other computation |
| ledger; trial | the file `RESEARCH_LOG.md`; one validation backtest in it |
| draw; draw 0 | one set of random numbers (samples and trees); the one used in the report |
| freeze; code version | locking the settings in `results/selected.json`; the first 12 characters of the SHA-256 of `src/` and `config.yaml` |
| spec 01 to spec 17 | design notes written before the code (kept outside git); their topics are in `CODE_STRUCTURE.md` |
| D1 to D21, I1 to I26 | numbered decisions: D1 to D20 are listed in `memory.md` §5, D21 and I1 to I26 in `progress.md` §4 |

---

## 11. Problems and solutions

| Problem | What to do |
|---|---|
| `uv: command not found` | open a new terminal, or add `~/.local/bin` to `PATH` |
| `uv sync` finds a wrong Python | `uv python install 3.12`, then `uv sync --python 3.12` |
| proxy or package mirror | set `HTTPS_PROXY`, or `UV_DEFAULT_INDEX` for a mirror |
| a package must be compiled (Intel Mac) | two dependencies of Jupyter have no ready-made file there: use `uv sync --no-dev`, or install Xcode's command-line tools |
| the Yahoo download fails or is limited | run `00_download.py` again: the files already downloaded are kept |
| Jupyter does not show the kernel | run the `ipykernel install` command of Section 1 again, then restart Jupyter |
| tests are skipped with "frozen panel missing" | prepare the data (Section 4) |
| the raw data changed (new download) | run `01_panel.py` again: it also removes the signals saved from the old data, and the next run computes them again. Do not run `02_signals.py` in the submitted folder: it rewrites Tables 1 and 2 in `results/tables/` |
| a script stops with "results/selected.json is frozen" | expected in the submitted folder (Section 5.2) |
| the notebook prints "PDF: not built" | the PDF is never built in quick mode. In full mode it needs the test period (`RUN_TEST = True`), and in full and report mode a LaTeX program (Section 3) |

---

## 12. Use of AI tools

The code was written with Claude Code (Anthropic) under the author's direction. `progress.md` §7 lists the tools,
their versions, the tasks and how each result was checked. The declaration at the end of the report is based on it.

---

## 13. Demo app

`app/` holds a Streamlit application that presents the project. It is not part of the graded report and changes
nothing in the study: it reads a copy of the saved results (`app/bundle/`), so it needs neither the downloaded data
nor a new run.

**Start it on your machine**, from the folder of the project:

```bash
uv run --with-requirements app/requirements.txt streamlit run app/streamlit_app.py
```

The browser opens at `http://localhost:8501`; Ctrl+C in the terminal stops the app. Only this machine can open it
(`--server.address 0.0.0.0` lets others in). The first start installs the packages of `app/requirements.txt` in a
separate environment and takes longer. With plain `pip` (Python 3.12), in a new environment:
`pip install -r app/requirements.txt -e .`, then `streamlit run app/streamlit_app.py`.

**What it holds:** three sections.

1. *The study*, thirteen pages: the problem, the data and the 30 instruments, the forecast, the limits and costs, the
   scenarios, each of the seven methods in twelve parts (objective, constraints, scenarios, how it is solved, a real
   decision, what it gave), the algorithms for the tree, the backtest, the measures, the workflow, and how a fund
   would use such a model.
2. *Results*, eight pages: Scoreboard, Performance, Costs and trading, Risk and limits, Books and attribution,
   Stochastic programming, Algorithms, Reliability.
3. *Lab*. The decision lab solves one week of 2013 to 2019 with the study's own models and the visitor's settings (24
   weeks are stored with the app; with the prepared data on the machine, all 365 can be chosen). It shows the books, the
   use of the limits, the trades, the loss in every scenario and the value of information. Saved variants compares the
   18 backtests that the study ran to choose three settings. The backtest lab runs whole years: any months of 2013 to
   2019, any of the methods, with the visitor's settings beside those of the study, on the same weeks. A run can be
   paused, resumed and cancelled. The page counts the settings that were tried and says how high a Sharpe ratio luck
   alone would reach. It needs `data/processed/panel.parquet` (Section 4): on a machine that has it, it works at once; on the
   web, the visitor can give their own copy, which is read inside the browser and sent nowhere.

**Two languages.** The switch at the top right of every page changes the whole app between English and Chinese and keeps
what was chosen on the page. `?lang=zh` at the end of an address opens the app in Chinese. In the Chinese version the
names of the methods and the usual technical terms (Sharpe, NAV, CVaR, cut) stay in English, and so do the files that
can be downloaded.

**On the web:** `https://weyoweyo.github.io/IFT6512-Projet-Final/`. The same code runs there inside the browser of the
visitor (stlite), without a server, so that GitHub Pages can host it. `.github/workflows/app.yml` tests, builds and
publishes it at each push that changes the app. (In a copy of this repository, Pages must be switched on first: Settings,
Pages, Source: "GitHub Actions".) The first visit downloads Python and the packages, and takes about
20 seconds on a laptop with a fast connection; later visits take about 10.

**Change it.** The saved results of the app are written again with `uv run python app/tools/build_bundle.py` (needs
`results/` and the data of Section 4), and the web site with `uv run python app/tools/build_site.py`, which writes
`dist/`; `python3 app/tools/serve_site.py` shows that folder on your machine as GitHub Pages would.
`CODE_STRUCTURE.md` (Section 12) explains the code.

**Check it:** `bash app/tools/check.sh` (needs Node.js and Chrome for the test in the browser; `--quick` leaves
that test out). `node app/tools/e2e.mjs --browser firefox` (or `webkit`, the engine of Safari) repeats the test in the
other browsers; the head of that file says how to install them.
