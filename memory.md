# memory.md — durable context for this project

Read this file first, then `progress.md`. This file holds what stays true from one
session to the next. `progress.md` holds what changes: status, checklist, log.

Last updated: 2026-12-29 (evening: final check of all the files).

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
   (the author's choice), as are `.agents/`, `.claude/` and `.DS_Store`.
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
