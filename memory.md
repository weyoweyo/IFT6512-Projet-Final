# memory.md — durable context for this project

Read this file first, then `progress.md`. This file holds what stays true from one
session to the next. `progress.md` holds what changes: status, checklist, log.

Last updated: 2026-12-29 (late night: the demo app, §11).

## 1. The project

Final project of IFT6512 *Programmation stochastique* (Université de Montréal,
Autumn 2026): **"Stochastic Programming for a Multi-Strategy, Multi-Asset
Portfolio"**. Individual work, 40% of the grade for the final report.

A fund with NAV $100M rebalances weekly a leveraged book of 30 instruments. Five
rule-based strategies ("sleeves") produce return forecasts. Three stochastic
programs build the book and are compared with three simple baselines in a
backtest. The question is whether stochastic programming improves return, risk
control or trading cost, and it is a valid result if it does not.

- The brief: `docs/interim_report.pdf` (the interim report, already graded).
- What to build: `docs/specs/README.md` and memos 01–17.
- **Deadline: end of December 2026.** Final report, code and data.

## 2. Rules that constrain the work

Course rules (full text in `.claude/skills/ift6512-stochastic-programming/references/project-requirements.md`):

- Final report 10–15 pages, strict, no appendix. Bibliography and AI declaration
  are outside the count. The report must stand alone and integrate the feedback
  on the interim report.
- Must show: VSS and EVPI; out-of-sample evaluation; convergence of the methods;
  limits and extensions. Subproblems solved with HiGHS or Gurobi.
- Code and data are submitted. A README maps each table and figure to a script.
  Seeds fixed. If GitHub: the instructor has access and the report gives the commit.
- Every reference verified at the source. Never cite the course notes. An invented
  reference is an integrity offence.
- AI use is allowed and must be declared: tools with versions, tasks, parts, how
  the output was verified. **The author must be able to explain every equation
  and every line of code.**

Working rules for any assistant on this project:

1. **Privacy.** No name, student number or email of the author in any file, commit
   message or request to an outside service. Outside services receive only ticker
   symbols and public URLs.
2. **Git.** Commit or push only when the author asks. `docs/` is ignored by git
   (the author's choice), as are `.agents/`, `.claude/` and `.DS_Store`. One standing permission
   (2026-12-29, for the demo app of §11 only): a commit `M<n>: …` and a push to `main` at the end
   of each milestone of `docs/plan-app.md`, once its checks pass. It covers `app/`, the workflow
   file, `.gitignore` and the records; not `src/`, `config.yaml`, `results/`, the report or a
   forced push.
3. **Read-only folders.** `.claude/`, `.agents/` and the knowledge hub at
   `~/Documents/multi-agent-quant-system` are never edited
   (`.claude/skills/build-quant-app/references/wiring.md`).
4. **The test period is a vault.** 2020–2026 is not used for any design choice or
   tuning. It is run once, after all settings are frozen. See §8 for what has
   already been seen. **The test run is done (2026-12-29); never run it again.**
5. **Judgement calls are recorded.** On 2026-12-28 the author asked for an independent
   first version ("use your best judgement"). Every decision taken without sign-off is
   listed in `progress.md` §4 (D21, I1–I26) so that the author can review it.
6. **Honest reporting.** Report what the checks showed, including weak results.
   Mark anything taken from memory as unverified.
7. **Keep the records.** Update `progress.md` at the end of each work session: the
   checklist, the log and the AI-use log.
8. **The code stays at the frozen version.** `results/selected.json` records code version
   8f17b30aafa2 (SHA-256 of `src/**/*.py` and `config.yaml`). Do not edit `src/` or
   `config.yaml` any more: the submitted commit must reproduce the test run. Report-only work
   goes in `scripts/` (not hashed): 91 (tables), 92 (figures), 93 (numbers quoted in the text), and the
   three checks added at the final reviews, 22 (E3a at λ_ms = 0), 23 (other random draws) and 24 (progressive
   hedging with the adaptive rule as published).
9. **Recompile the report after every change to `reports/main.tex`** (the author's rule,
   2026-12-29). Each time the author asks for an update of `main.tex`, recompile so that
   `reports/main.pdf` is the new version: `cd reports && tectonic -X compile main.tex`
   (Tectonic 0.17.0, installed with Homebrew). Then check that there is no warning and that the
   body stays within 15 pages. The same applies after regenerating `reports/tables/` or
   `reports/figures/` (scripts 91 and 92). `main.pdf` is git-ignored and is not uploaded to
   Overleaf. A number quoted in a sentence must agree with `reports/tables/text_numbers.csv` (script 93).
10. **No new computation on the test period**, not even for a check. The checks added after the test run
   use validation dates only. Reading the saved test results in `results/e4/` is fine.

## 3. Where things are

| Path | What |
|---|---|
| `docs/interim_report.pdf` | The brief. Contains personal identifiers: do not quote them |
| `docs/specs/README.md` | Index of the specs, tag legend, decisions D1–D20, what to expect |
| `docs/specs/01…17-*.md` | One memo per component: Decision, Evidence, [GEN], Rejected, Test plan |
| `docs/specs/probes/` | Exploration scripts behind every [DATA] number, and their data in `data/` |
| `.claude/skills/` | 32 knowledge notes (finance books, course notes). Read-only |
| `.claude/skills/ift6512-stochastic-programming/` | Course notes: use to build, never cite |
| `memory.md`, `progress.md` | This file and the status file |
| `src/spmm/` | The package; `CODE_STRUCTURE.md` maps every module to its spec |
| `scripts/` | One thin script per step; they write to `results/`. `run_folder.py` and `report_view.py` serve the notebook |
| `notebooks/run_project.ipynb` | Reproduces the report (modes quick, full, report). Writes only to a new folder `runs/<date>_<time>/`, never to `results/` |
| `tests/` | pytest suite: golden cases of every spec and the honesty checks |
| `config.yaml` | Every parameter, with its source |
| `data/raw/` (not in git, manifest is), `data/processed/` (cache), `data/static/`, `data/NOTES.md` | Frozen downloads, panel and signal caches, hand-written tables, data notes |
| `results/` | Experiment outputs; `results/quick/` for smoke runs; `results/selected.json` once selected |
| `RESEARCH_LOG.md` | Append-only ledger: one line before and one after each validation backtest |
| `README.md` | Environment set-up, how to run, script → table/figure map |
| `reports/` | The final report for Overleaf: `main.tex`, `references.bib`, `tables/` (scripts 91 and 93), `figures/` (script 92). Build files are git-ignored |
| `app/` | The demo app (§11): `streamlit_app.py`, the package `spmm_app`, `site/` (templates, two shipped wheels), `tools/` (bundle and site builders, stand-in server, browser test, `check.sh`), `bundle/` (committed copy of the saved results, built by `build_bundle.py`), `tests/` |
| `.github/workflows/app.yml` | Tests, builds and publishes the site of the demo app to GitHub Pages |
| `docs/specs/18…21-app-*.md`, `docs/architecture-app.md`, `docs/plan-app.md` | Specs, architecture and plan of the demo app (signed off 2026-12-29) |
| `dist/` | The built site (git-ignored) |

Tags used in the specs: [IR] interim report; [KB] knowledge note with file and
line; [CN] course notes; [DATA] measured by a probe; [GEN] the designer's own
judgment; D*n* a deviation from the interim report that needs sign-off.

## 4. The design in one page

**Instruments (fixed order 0–29).** Sector ETFs XLK XLF XLE XLV XLI XLP XLY XLU
XLB; country ETFs EWC EWG EWU EWA EWH EWS EWT EWY FXI; commodity ETFs GLD SLV USO
UNG DBB DBA; futures ES NKD ZT ZF ZN ZB.

**Time.** Sample 2007-05-01 to 2026-10-30 (4,908 trading days). Decision after the
close of the last trading day Monday–Wednesday of each week; trade at the next
close. A decision belongs to the period in which it is executed:

| Period | Decisions | Complete weeks |
|---|---|---|
| Burn-in | 2007-05-02 … 2012-12-26 (296) | – |
| Validation | 2013-01-02 … 2019-12-24 (365) | 364 |
| Test | 2019-12-31 … 2026-10-21 (356) | 356 |

Stress week: VIX ≥ 25 at the decision.

**Data.** Yahoo Finance (prices, dividends, volume, VIX); the Federal Reserve
zero-coupon curve file (Gürkaynak, Sack and Wright); the Kenneth French library
(monthly bill rate). ETF excess return = adjusted-close return − daily bill rate.
Futures return = close-to-close change, repaired around each quarterly roll.

**Forecast.** α_i = ϑ · Σ_k w_k · IC_k · σ̂_i · Z^k_i, with ϑ = 0.5, w_k = 1,
scores Z in [−2, 2], σ̂ the floored weekly EWMA volatility (φ = 0.94), IC_k a
pooled regression slope shrunk toward the five-sleeve average (prior 520 weeks)
and floored at 0.

**Sleeves.** BETA: long-only risk parity over 21 instruments. TREND: time-series
momentum at 21, 63 and 252 days on 12 instruments. CARRY: carry-to-risk ranked
within three asset classes, 19 instruments. COUNTRY: momentum and value across 11
equity markets. SECTOR: 6- and 12-month momentum across 9 sectors. Each sleeve
also has a stand-alone portfolio at 10% volatility, used by B1, by the multistage
model and for attribution.

**Scenarios.** Filtered historical simulation: six daily steps (one lag day, five
holding days) from standardized past returns, a volatility multiplier capped at 3,
kernel weights on log VIX distance and age (default b = 0.30, τ = 1260 days; **selected
b = 0.15, τ = ∞**), returns re-centred so their weighted mean is α. Samples of N scenarios are drawn
from this pool with a seed built from (6512, date, experiment, replication).

**Limits (24 rows).** Risk-weighted leverage ≤ 4 (ω = annual volatility / 15%);
capital use ≤ 0.9; net exposure, both sides: risk-weighted by asset class (equity,
Treasury, commodity; 1.5) and notional by currency (eight currencies; 0.5). After
a scenario the leverage allowance is divided by the volatility multiplier. Plus
trade caps (10% of the 60-day median dollar volume), position caps (5 trade caps)
and a per-instrument risk cap (0.5/ω).

**Costs.** Half-spread + fee + impact (0.7 · daily volatility · √(trade/ADV)); in
the optimization a linear allowance; short-ETF fee 0.5% a year.

**Models.**

| | Model | Solver | Spec |
|---|---|---|---|
| (i) CC | Joint chance constraint on the limits after one week: MILP (Form A) and CVaR approximation (Form B), N = 250 | HiGHS | 11 |
| (ii) SP, SP-CVaR | Two-stage LP: book today, forced trades next week as recourse; mean plus λ·CVaR₀.₉₅ | HiGHS | 12 |
| (iii) SP-MS | Multistage allocation among five sleeves and cash, two regimes. The algorithms are compared at H = 3 (512 paths); the method SP-MS uses the selected H = 4 (500 paths). Extensive form, progressive hedging (fixed and adaptive penalty), SDDP | HiGHS, Clarabel | 13 |

Baselines: B1 equal-risk mix without optimization; B2 mean-value LP; B3
mean–variance. Seven methods in the final comparison: B1, B2, B3, CC, SP,
SP-CVaR, SP-MS.

**Experiments** (spec 15): E0 scenario settings; E1 chance constraint on 24
dates; E2a sample size; E2b VSS and EVPI; E2c risk aversion and static vs.
recourse; E2d VSS against fund size; E3a algorithms; E3b value of stages; E3c
tree quality; E4 final comparison; E5 robustness. Settings are selected on
validation with the score S = mean/CVaR if the mean is ≥ 0, mean·CVaR otherwise,
among candidates whose volatility is at least half of B1's (in E3b: of an equal mix of the five sleeves).

**Selected and frozen (2026-12-29):** b = 0.15, τ = ∞, N = 100 mean-matched, Form A with ε = 1%,
λ = 0.05, λ_mv = 2, H = 4, λ_ms = 0.05. Three checks were added after the test run, on validation dates
only: E3a at λ_ms = 0 (script 22), *draws* (script 23) and the adaptive rule of PH as published (script 24).

## 5. Decisions that go beyond the interim report

Taken by the assistant; the author has not confirmed them one by one. They are fixed since the freeze.

Key ones first: **D4** ("equal weights" means w_k = 1, with ϑ = 0.5), **D8**
(scenarios re-centred on α), **D10** (per-instrument risk cap).

D1 futures roll repair · D2 monthly French bill rate · D3 volatility floor · D5
shrunk, non-negative IC · D6 refined sleeve rules · D7 scenario week includes the
execution lag · D9 liquidity caps on all instruments and on normal trades · D11
slack on today's limits · D12 impact allowance and short fee in the optimization ·
D13 constant futures margins · D14 multistage tree: free cash, re-centred, 4 + 4
outcomes by next regime · D15 SP-MS passes weights and a leverage cap · D16 the
twelfth stress date has VIX 24.5 · D17 selection score · D18 (b, τ) chosen by VaR
accuracy · D19 progressive hedging in basis-point units · D20 experiment-plan
refinements. Reasons: `docs/specs/README.md`.

Added at implementation (`progress.md` §4): **D21** λ_ms selected with H in E3b (at
λ_ms = 0.05 the root is all cash), so E3b runs before E3a and E3c; I1–I26.

## 6. Facts learned from the data (not obvious, expensive to rediscover)

- Yahoo's continuous futures series jump at each quarterly roll (March, June,
  September, December). The jump sits on an anchor day and the next trading day:
  ES the third Friday; NKD the **second** Friday; ZT and ZF the last business day
  of the month; ZN and ZB seven business days before it. Those two days are
  replaced by β times a proxy return (spec 01).
- The French **daily** bill rate is rounded to 0.01% a day (2.5% a year in
  December 2019, when the monthly file gives 1.7%). Use the monthly file.
- NKD is a dollar-denominated (quanto) Nikkei future. Its repair proxy is EWJ in
  dollars, not converted to yen: residual 78 bp a day against 93 bp. Its carry has
  a quanto term (spec 06).
- The first day with all 30 standardized returns is 2007-07-16.
- Only 11 decision days of 2013–2019 have VIX ≥ 25. Stress share: 32.8% of
  decision days in 2007–2012, 3.0% in 2013–2019.
- DBB and DBA are close to untradeable at $100M: the daily trade cap is 0.07% and
  0.32% of NAV, so they can hold at most 0.4% and 1.6%. The Nikkei future trades
  $0.3–0.9bn a day.
- **The capital limit binds, not the leverage limit.** An equal-risk book at 10%
  volatility needs 1.0–3.1 times NAV in capital, so B1 runs at about 3–9% volatility.
- The mean–CVaR objective is positively homogeneous: it switches the book on or
  off. Best ex-ante mean/CVaR ratio 0.04–0.22, so expect empty books at λ = 0.2.
- Prototype sleeves, gross Sharpe ratio of the simple mix: 1.36 in 2008–2012,
  −0.13 in 2013–2019. Validation will be about losing less.
- Before the re-centring, the weighted mean of the scenarios is 16 bp a week in absolute value on
  average, and up to 250 bp (UNG, 2018-12-19); the forecasts are 2 bp on average (30 instruments, 365
  validation decisions, selected b and τ). Hence the re-centring.

Learned while implementing:

- HiGHS interior point **without crossover** stopped 8.6 bp above the optimum (status Unknown)
  on the 1,372-scenario pool LP; dual simplex is exact and faster. Use dual simplex.
- Clarabel's `DefaultSolver.update(P=..., q=...)` works only with `presolve_enable = False`.
- On the real trees at λ_ms = 0.05, progressive hedging converges on the two 2018 dates for
  ρ ≥ ρ_ref, and on 2015-08-26 with a fixed 10ρ_ref (244 iterations); elsewhere the adaptive penalty
  grows by 10⁴ to 10⁶ and PH stops 22–57 bp from the optimum. SDDP reaches the extensive-form value in
  14–34 iterations on every tree (full E3a, 2026-12-29).
- Without the CVaR term (λ_ms = 0, script 22) PH never stops at a wrong point: the 12 adaptive runs end
  within 0.006 bp (10 converge, 2 reach 500 iterations), 3 of the 12 fixed ones converge. So the wrong stops of
  the adaptive rule come from the CVaR term, which ties all the paths together through η. Zehtabian and Bastin
  (2016) report no wrong stop of their rule, on eight linear problems without a risk term; `ph.py` has their
  constants, their ρ₀ and their stopping test (equation 10).
- **The adaptive rule of `ph.py` is not exactly the published one** (found at the second final check, 2026-12-29;
  the code is frozen, so it stays). Step 1 of the paper compares ρ·E‖x − x̂‖² with σ times the mean over the paths of
  |f_s + π_s'(x_s − x̂_s)|; the code takes the mean without the absolute value. In Model 3 this mean is negative while
  a gain is expected, so Steps 2 and 3 are never reached. The code also skips Step 2 at the first iteration.
  `scripts/24_ph_published_rule.py` runs the 24 adaptive runs with the paper's tests (`results/e3a_published_rule/`):
  at λ_ms = 0.05 the six wrong stops remain (23–58 bp) and six runs converge; at λ_ms = 0, 11 of 12 converge within
  0.006 bp and one stops 0.19 bp away (2018-12-26, start 5×). The conclusion of Section 5.6 stays; Table 8 and
  Figure 3 show the runs of the package.
- At λ_ms = 0.05 the multistage root is all cash for H ≤ 2 (and on the E3c trees at H = 3); in the
  E3b weekly simulation H ≥ 3 holds sleeves.
- **Why VSS ≈ 0 and SP ≈ B2**: the loss is linear in the returns as long as no limit is broken, and the mean-value
  problem keeps the same mean. Only forced trades break this, and they are cheap (at most 11 bp a year). The
  re-centring on α is not the cause.
- **The error of the forecast is tiny in one week**: the expected gain of a book is 3% to 6% of its weekly volatility
  (B3, CC, SP-CVaR), so scenarios that include this error would hardly change a weekly book.
- Validation 2013–2019: only B3 ends above its start; all Sharpe ratios within ±0.7.
- **Model 3 leaves out the trading costs inside the sleeves**: μ is measured before them. At the
  selected setting the root expects +7.4 bp a week and realizes −8.9 bp; these costs are 7.2 bp of it. With
  them taken off the forecast, the model holds only cash in every week (script 23, `sleeves`).
- **Thin trees take risk**: with about 512 paths a longer tree has fewer outcomes per node (512, 22–23, 8,
  4–5). At H = 2 and λ_ms = 0.05 the model is all cash in every week with 16 or 22 outcomes per node, and in
  only 7% of the weeks with 8 (script 23, `outcomes`). E3b mixes the horizon and this effect.
- **The trees of SP-MS are not stable** (H = 4, λ_ms = 0.05): on 5 of the 12 E3c dates some trees are all
  cash and others ask for a leverage of up to 4. E3c is stable at H = 3, λ_ms = 0 only.
- **The random draw decides SP-CVaR and SP-MS**: over five draws the validation Sharpe ratio is −1.02 to
  −0.37 and −0.78 to −0.04; for B2, SP and CC it moves by 0.1 at most (script 23, `books`).
- At λ = 0.05 the two-stage model opens a book from cash in only 4 of the 365 weeks (April and May 2013).
- The repair of the futures series misses two contract changes, ZN and ZB in December 2013 and September
  2015 (false daily returns of −0.5% to −1.2%; at most −2.5% of NAV over validation; ranking by Sharpe ratio
  unchanged, by net return CC and B1 exchange places 2 and 3),
  and the Bank of Japan table stops in January 2025 (`data/NOTES.md`). Found after the test run, so not corrected.
- pandas indexes read from parquet may have a non-nanosecond unit: never round-trip dates
  through `asi8`; store `datetime64[ns]`.

## 7. Not verified: taken from memory

These values were used in the runs and are still to be checked at the source by the author: the older rows
of the Bank of Japan policy-rate table (spec 06; the later moves were checked, see `data/NOTES.md`); expense
ratios of GLD and SLV (06); futures multipliers, tick sizes and margin ratios (10). The report calls them
"constants that I set, not real quotes" (Section 6).

Checked since: the farmer problem reproduces the textbook values; the option names of the solvers work; the
details of every reference with a DOI were compared with Crossref (2026-12-29). Grinold and Kahn, RiskMetrics
and Israelsen are not cited in the report.

## 8. What has been seen of the test period

`probes/probe6.py` printed the share of stress days and the regime transition
counts for 2020–2026, and data-coverage counts for that period were computed. An
early version of `scripts/01_panel.py` printed three daily returns above 25% dated
after 2019-12-31 (now counted, not shown). No return of any strategy, sleeve or
portfolio after 2019-12-31 had been computed before the single test run of
2026-12-29 (`progress.md` §5 and §8). None of it was used for a design choice. The probe data files and the frozen raw files contain 2020–2026; the code
loads them truncated at 2019-12-31 unless `allow_test=True` (`e4.run_test`, and the optional `e4.run_e5`,
which was never run). `progress.md` §8 lists what was seen after the test run.

## 9. Practical notes

- Environment: `uv sync`; tests `uv run pytest` (116, 40 s; `-m "not slow"` 5 s); lint
  `uv run ruff check src tests scripts`; quick end-to-end `bash scripts/run_all.sh --quick`
  or the notebook with `MODE = "quick"` (about 4 minutes). The full validation run takes 1 h 26 min with
  `--processes 6`, plus 15, 17 and 5 minutes for scripts 22, 23 and 24. `run_all.sh` without `--quick` refuses to run
  where `results/selected.json` is frozen.

- Run a probe: `cd docs/specs/probes/data` then
  `uv run --no-project --python 3.12 --with pandas --with numpy --with scipy --with scikit-learn --with yfinance --with requests python ../probe10.py`.
- The machine has 8 cores (4 fast) and 16 GB. Use one thread per solver and
  several processes.
- Python's built-in `hash` changes between processes: build seeds with SHA-256.
- An assistant's shell may be returned to another folder between commands: use
  absolute paths, and never write inside `.claude/`.
- Temporary folders can be wiped by a reboot. Anything worth keeping goes in the
  repository.

## 10. How to resume

1. Read this file and `progress.md`.
2. Read `docs/specs/README.md`, then the memo of the component in hand.
3. Read `CODE_STRUCTURE.md` before changing code. Do the next unchecked item of
   `progress.md`; run `uv run pytest` before and after.
4. At the end: update the checklist, the log and the AI-use log in `progress.md`;
   update this file only if something durable changed.
5. For the demo app: read §11, then `docs/plan-app.md` (the next unchecked milestone and its
   acceptance list) and `docs/architecture-app.md`; run `bash app/tools/check.sh` before and after.

## 11. The demo app (`app/`): rules and facts

A Streamlit app for the finished study: section 1 explains it, section 2 shows its saved results,
section 3 is a lab. It is served as a static site at `https://weyoweyo.github.io/IFT6512-Projet-Final/`
(GitHub Pages serves files only, so the app runs in the visitor's browser with stlite) and it runs
on a laptop from the same files. **It is not part of the graded report**: the report names commit
b0e881e, which has no app. Specs `docs/specs/18`–`22` (decisions A1–A13 in `docs/specs/README.md`),
architecture `docs/architecture-app.md`, plan with the acceptance list of each milestone
`docs/plan-app.md`. Status and the decisions taken while building (P1, P2, …): `progress.md` §3
(Phase 4) and §4.

**Signed off by the author (2026-12-29).** Strict data policy: no downloaded price, return or volume
history on the site (Yahoo's terms). The address above. The public site offers a decision lab on 24
stored dates and the saved variants; custom backtests need the history (a local run, or the visitor's
own files). Push at the end of each milestone; the Pages switch (Settings → Pages → Source: "GitHub
Actions") is the author's own action; at the review (M8) only the fixes the author approves are made.

**Commands** (from the repository root; `APP` = `uv run --with-requirements app/requirements.txt`).

- `bash app/tools/check.sh` is the definition of done: lint, tests of the app, the frozen-code check,
  the study's tests, the site build, the browser test. `--quick` leaves out the study's tests and the browser test.
- Local run: `APP streamlit run app/streamlit_app.py`. Tests of the app: `APP pytest app/tests -q`.
- Site: `uv run python app/tools/build_site.py` writes `dist/`; `python3 app/tools/serve_site.py`
  serves it like GitHub Pages; `node app/tools/e2e.mjs` tests it in the installed Chrome, or with `--browser firefox` / `webkit`
  (`npm ci --prefix app/tools` once; `--base <address>` tests a site that is already served);
  `node app/tools/shots.mjs --out <folder>` takes screenshots of every page, light and dark, wide and phone.
- Bundle: `uv run python app/tools/build_bundle.py` (needs the data and `results/`; about 5 s). It prints what
  changed against the committed bundle; run it with plain `uv run`, so that the bytes stay the same.

**Invariants.**

- `src/`, `config.yaml`, `pyproject.toml`, `uv.lock`, `results/`, `reports/`, `RESEARCH_LOG.md` are not written by the app or by its tools.
- Imports go down only: views → services → ports ← adapters. `spmm` is imported in the package `engine/` only; Streamlit in `views/`, `charts/` and the entry point only. `wiring.py` alone names an adapter.
- The app reads the bundle, never `results/`. Every number on a page comes from the bundle, `selected.json` or `config.yaml`.
- One code base for the laptop and the browser: no thread, subprocess, `sleep`, `asyncio.run`, top-level `await`, network call or file write.
- Every page, download and lab result carries the stamp {code version, settings hash, manifest hash, commit}.
- One colour per method, fixed; one y-scale per chart; a table under every chart.
- Two languages: English is the source and the key, Chinese is `content/zh/` (style of the author: easy, concise, very natural;
  English for technical terms). A text that is changed or added gets its Chinese in the same commit. Downloads, the
  stamp and the references stay in English.

**Point in time.** A decision uses what the engine's `WeekContext` knew on its decision day.
No file of the site goes beyond 2019-12-31 except saved results of the test period, which are
marked `recomputable: false` and are only read.

**Desk rules.** The hub is read-only. No component without its spec memo. A spec that is
mostly [GEN] goes to the author before it is built.

**Research integrity (non-negotiable)** — the block of the `build-quant-app` workflow, word for word:

- RESEARCH_LOG.md is an append-only trials ledger: every backtest/evaluation run
  adds one line (date, config hash, what changed, why, headline stats). Editing or
  deleting past lines is forbidden.
- Never gate, accept, or reject work on backtest performance; gates are tests and
  methodology. Reporting a bad result honestly is success.
- Costs on by default in every committed artifact; sensitivity (×2 costs) shown.
- No in-sample-fitted hyperparameters without a written walk-forward protocol spec.
- Point-in-time everywhere; the truncation-invariance test covers every registered
  signal; survivorship and multiple-testing caveats appear in every decision memo.
- Golden frames regenerate only via `make golden` with a human-reviewed diff.

How this block applies here: the study's `RESEARCH_LOG.md` stays the ledger of the study and
the app never writes it; a visitor's runs go to the session ledger of the lab. Building the
app needs no new trial; if a full-period run with new settings is ever made while building, it
is added to `RESEARCH_LOG.md` by hand with the tag `app`. The app chooses no setting. The "golden
frames" are the bundle and the decision store: they are regenerated only by `build_bundle.py`,
and the summary of what changed is shown to the author before it is committed. The lab offers
the cost multiplier up to 3, so the sensitivity to doubled costs can be seen on any decision.

**Forbidden.** Any look-ahead; a way to switch costs off; a code path to the test period;
deleting or weakening a test to pass; editing the hub, `.claude/` or `.agents/`; a personal
identifier in any file; a heavy new dependency without a line in `progress.md` §4; publishing
anything the author has not allowed.

**Facts learned while building** (measured in headless Chrome on the built site, 2026-12-29):

- stlite 1.16.0 is Streamlit 1.69.0 on Pyodide 314.0.8: Python 3.14.2, numpy 2.4.6, pandas 3.0.2,
  pyarrow 22.0.0, scipy 1.18.0, highspy 1.13.1, clarabel 0.11.1, altair 6.0.0, pyyaml 6.0.3. The
  laptop has Python 3.12 and the versions of `uv.lock`; `app/requirements.txt` pins Streamlit and
  Altair to the browser's versions. The entry point may live inside the mounted archive.
- Two dependencies of Streamlit (python-multipart, itsdangerous) are not in that Pyodide release:
  left alone, the browser fetches the newest version of each from PyPI at every visit. They are
  shipped in `app/site/wheels/` with a hash check. The browser test fails on a request to any host
  other than the site and `cdn.jsdelivr.net`.
- Vega-Lite in Streamlit draws an empty chart when a time domain is given in milliseconds: give
  `alt.DateTime`. The height of a chart includes its axes and legend (`FRAME`, `LEGEND` in `charts/figures.py`).
  A bar or cell with `x` and `x2` takes its time domain from the data (an explicit one gives a warning). A constant
  `fill` is copied into the legend: draw it in a layer of its own. Above 2,000 marks Streamlit draws on a canvas.
- On a phone a legend is cut unless its columns fit the longest name: `_columns` in `charts/studies.py`.
- The flag `recourse` of `runs.parquet` is the word "with" or "without", never a yes or no. The study's test of two
  Sharpe ratios divides by n, its tables by n − 1: the two differences differ by √(n/(n − 1)).
- `st.download_button` works in the browser with a string, not with a function (no threads). It first asks
  for its file at `https://stlite.invalid/`, a name that never resolves; `app/site/index.html` answers that.
- A widget with `bind="query-params"` writes the text that it shows, not the option behind it: the options
  of the controls are therefore their own labels. `st.query_params.to_dict()` keeps only the last value of a
  repeated name; use `get_all`.
- The browser paints nothing while Python is busy, and a plain `st.rerun()` starts the next run
  before the paint. A message before a slow call needs `frame.announce` (a timed fragment brings the
  next run). Long work must be cut into steps driven the same way.
  Two waits in a row need fragments with different names (`frame.after_the_paint`): otherwise calls of the first timer,
  still in the queue, end the second wait before its message is painted. A widget that is not drawn during a wait
  forgets its value in the browser, not in `streamlit.testing`.
- A click interrupts the run of a page at any line. What belongs together in the session is therefore one immutable value,
  stored in one step (`services/bench.py` for the backtest lab).
- Streamlit reads `app/.streamlit/config.toml` on a laptop; `build_site.py` hands its options to the browser, without those of
  the server and of the terminal.
- After `st.stop()` or a rerun request Streamlit draws nothing more, not even in a `finally` block:
  the stamp is drawn first and placed last (`frame.run`).
- `streamlit.testing` drives `st.navigation`, `st.switch_page` and reruns, but has no timer: page
  tests set the session keys of `frame.announce` themselves.
- `st.navigation` puts the page into the path. On a static host a reload gives `404.html`, which
  redirects to `?page=…`; the app then switches page and keeps the rest of the query.
- A local Streamlit server answers 404 twice (`/<page>/_stcore/…`) on a direct page address: its own
  probing, not a fault of the app.
- The bundle must never hold the exact book of a week, only means over four weeks rounded to 1% of the NAV (P37):
  `market_history.py` attempts to work returns back from the books at each build.
- The bundle must never hold gains by group of instruments per week: with the weekly books they give back
  the weekly returns of the futures (`progress.md` P11). Per calendar year is safe. Any new weekly table is
  checked the same way before it is published.
- The decision store (`app/bundle/lab/`, built by `build_store.py`) has a closed list of arrays (`ARRAYS`). The days of the
  scenario draws are not on it: they would date 85% of the trading days (P20). An array is added only after a look
  at what it gives away.
- From cash, SP-CVaR holds nothing on all 24 stored dates and SP-MS on 21; with the study's own book they trade.
- The browser test waits for what it expects (number of charts, nothing cut) and never for a fixed time alone: a slow machine
  needs longer. A page that is left early writes errors in the console (cut modules and fonts, Python stopped): the test ignores
  these texts within one second of a change of page (`UNFINISHED`). Trace a new text before adding it. In WebKit it
  presses buttons without the mouse (`clickWithoutMouse`).
- A failure of the browser test on GitHub is written as a note on the run: read it at
  `api.github.com/repos/…/check-runs/<job id>/annotations` (the log needs a login). Never wait a fixed time in that
  test: GitHub's machine is slower than the laptop.
- Texts of section 1: a number in a text is a name between « » that `services/cards.py` or `services/quoted.py` fills
  from the bundle; a reference is `@Key`, linked to its DOI. The formulas of `content/` are compared with the report by
  `test_app_formulas.py`, label by label. A sentence that states a result without a number needs its own test in
  `test_app_lessons.py`: five such sentences were wrong when these tests were written (P27).
- A Markdown table does not scroll on a phone, it is cut: three narrow columns at most, otherwise `parts.boxes`. A
  formula may scroll, but is broken in lines that fit 374 pixels. The browser test measures both.
- On the 24 stored dates the tree of SP-MS always invests something; its weeks with cash only are in the test years.
- The variants with λ = 0.1 and 0.2 hold an empty book every week (`always_empty` in `runs`): their saved Sharpe
  ratio is rounding noise and is never printed. The interval of SP-CVaR in the test excludes zero (P12): sentences
  about significance are computed, never typed.
- The decision lab solves inside the form's click, keeps the answers in the session by request key, and asks each method
  only for the settings it reads (`OWN` in `services/lab.py`, checked by a test on every method and control): a setting that
  a method ignores must not make its book look like a new one. Every solved book is judged by one rule, the study's
  recourse problem with the fund's own forecast (`engine/judge.py`); it gives back the stored losses and the numbers of E2b and E2d.
- A message shown only in the run of a click is lost when the page draws itself again (`st.rerun`): what the visitor must
  know goes into the head of the answer.
- In `streamlit.testing`, set the widgets of a form and click its button without a `.run()` in between.
- The backtest lab runs the study's own `backtest.run`, one week per call: `engine/weekly.py` gives it a copy of the
  calendar on which only that week is "validation". Any cutting of the weeks gives the numbers of one call, and the whole
  period gives the saved runs to the cent. A window beyond 2019 is refused three times: by `BacktestRequest`, by
  the history (cut at 2019-12-31) and by the stepper.
- `services/job.py` is the job: an immutable value, advanced in pieces of 1.5 s so that the page stays alive. Pause,
  resume and cancel only change that value; a week that fails leaves the weeks before it untouched.
- Each method also runs with the settings of the study on the same weeks. When that reference covers a saved run, the
  page says whether the two agree. The session ledger counts distinct settings; a reference is not a trial.
- Windows of 52 weeks or less show no Sharpe ratio, and nothing per year.
- Speed in Chrome on the author's laptop, seconds per week: SP 0.19, SP-CVaR 0.22, CC with Form B 0.19, SP-MS 0.45, the
  others about 0.01. CC with Form A is refused there (Form B is used for both runs). Reading the visitor's file takes 7 s.
- Languages (`content/language.py`; memo `docs/specs/22-app-language.md`): `t("…")` is never called when a module is loaded
  (the language belongs to the visitor); a text with values uses `{name}`, and a name `en_…` is English grammar only. A
  finished chart is translated in one pass (`charts/words.py`): a category must change in the data, the order, the domain and
  the conditions together. Only tooltips get a title from a column: Vega-Lite writes the explicit titles of two layers side by side.
- Markdown does not close `**…。**` before a Chinese character (a sign, then a letter): write a space after the stars. The same holds
  for a bold formula. `unclosed` in `test_app_language.py` finds it.
- The address holds the words that a control shows, so they are Chinese in a Chinese link; `views/switch.py` reads both languages.
- Never write in `st.query_params` at each run: in a run that only redraws the page, Streamlit does not know what the browser has just
  written there and sends an old address back, which wipes the choice of the visitor (seen in WebKit). A control of the
  address is declared with `**show.linked("name")`.
- `app/tests/tour.py` lists 187 views, with those that only the public site shows; `visit(stop, "zh")` opens one.
- `gh` is not installed on the author's machine. The state of a workflow run and of the Pages site
  can be read from GitHub's public API without a token.
