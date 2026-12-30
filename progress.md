# progress.md — status, checklist and log

Read `memory.md` first, then this file; `CODE_STRUCTURE.md` maps the code. Update this file at
the end of every work session.

Last updated: 2026-12-30, evening (demo app: milestones M0 to M10 done and public, M10 being the Chinese version; the study and its report are unchanged since commit d1d0622).

## 1. Status

| | |
|---|---|
| Phase | **Validation done, settings frozen (code 8f17b30aafa2), test period run once (2026-12-29). Report written in `reports/`; two final checks of all the files done (models claude-opus-5-6, then claude-fable-5-2)** |
| Code | Package `spmm` in `src/` (about 7,000 lines); 21 numbered scripts, `run_all.sh` and two helpers of the notebook; `notebooks/run_project.ipynb`; 116 tests pass (`uv run pytest`, 40 s); ruff clean. **`src/` and `config.yaml` must stay at code version 8f17b30aafa2** (the frozen one) |
| Data | Frozen under `data/raw/` (manifest committed, files not in git); panel built |
| Results | Full validation results in `results/` (tables and figures in `results/tables/`, `results/figures/`; logs in `results/logs/`). `results/selected.json` frozen, `test_run_done` set. Test outputs in `results/e4/*_test/`; first attempt kept in `results/e4/test_attempt1/`. Three checks added after the test run, on validation dates only: `results/e3a_lambda0/`, `results/draws/` and `results/e3a_published_rule/`. Findings in §5 |
| Git | Commits 8a29945 and 2b97603 on `main`, both pushed to `origin`. 2b97603 holds all of 2026-12-29 (I21–I22, `results/` tables, figures and frozen `selected.json`, `reports/`, scripts 91–92, records); its code version is the frozen 8f17b30aafa2. `docs/` stays ignored. Then, all pushed: 835869e (names of the methods), 1e897bd (repository link), c1193ec (report sections 2.2, 4.1 and 5.7, `CODE_STRUCTURE.md`, the new notebook and its two helpers), 8af6dec (commit hash and AI declaration in the report). Then the final check of all the files: 81b0e02 (scripts 22, 23 and 93, report, documentation) and 8be3bea (its hash in the report). Then the second final check: b0e881e (script 24, corrections of the scripts, the tests, the notebook, the report and the documentation; the commit cited in the report) and the commit that puts this hash in the report |
| Deadline | End of December 2026 |
| Next step | (1) The author merges their own edits of `reports/main.tex` into the new version (they were never saved in this folder) and fills the placeholders: name, student ID, the line of the AI declaration on personal checks. (2) Compile the final PDF from the merged file. (3) Submit: the archive should include `data/raw/` and the raw `results/` (§2 item 4). (4) Demo app, separate from the submission: it is public (§3, Phase 4). The author reads the Chinese version and says whether to publish it (§2 item 7) |

## 2. Waiting on the author

1. **Review the implementation decisions I1–I27 (§4)** and the specs' D1–D20. The author asked
   for an independent first version; every judgement call is listed in §4 so it can be reverted.
2. **Feedback on the interim report.** Not seen by the assistant; the final report must integrate it.
3. **Values taken from memory**, to verify: futures margin ratios (D13), futures multipliers and
   tick sizes, the older rows of the Bank of Japan rate table, expense ratios of GLD and SLV. (The farmer
   data are confirmed: the code reproduces the book's −108,390.)
4. **Submission route**: StudiUM archive or GitHub. The raw data is not in git (I17); a StudiUM
   archive should include `data/raw/` and the raw `results/`: with them, everything can be rebuilt without a new
   computation (README, Section 2).
5. **Before the freeze** (validation run of 2026-12-29, §5):
   - Done: E3c rerun at λ_ms = 0 (the author's decision, I21). E2a kept as run: the plain
     scheme is informative; report the mean-matched column as exact (empty book).
   - Four selections sit at the edge of their grid: λ_mv = 2 (lowest), ε = 0.01 (lowest),
     H = 4 (highest), λ_ms = 0.05 (highest). **The author kept the grids of the specs**
     (2026-12-29); the report says so.
   - **Frozen** on 2026-12-29 at 14:38 UTC (code 0aa32f0d7ce9); after the fix I22, **frozen
     again** at 14:49:36 UTC with the same settings (code 8f17b30aafa2).
   - **Test run done** at 14:57:24 UTC (`test_run_done` in `selected.json`). Never run it again.
   - **One replay, approved by the author** (2026-12-29): the same test run, repeated with the same settings
     and code in `runs/2026-12-29_11-30-56/` to check that it reproduces. No setting was changed after it.
6. Is a Gurobi licence available? Only an optional cross-check; not used.
7. **Demo app.** The specs `docs/specs/18` to `21` were signed off on 2026-12-29 (A3: strict data policy, no
   downloaded market history on the site; A2: `https://weyoweyo.github.io/IFT6512-Projet-Final/`). The plan
   `docs/plan-app.md` (with `docs/architecture-app.md`) was signed off the same day.
   (a) Done (2026-12-30): the author switched Pages on; the site is public. The Chinese version (M10) is
   public too, at the author's request; they have not said whether they read all of it, and corrections are welcome. (b) Done at M8 (2026-12-30): the author chose
   to rewrite the past commits (P37) and to repair every finding. (c) GitHub still answers with the old commits
   to someone who knows their numbers, until its support team clears them; the old runs of the Actions tab show
   these numbers and can be deleted there.

## 3. Checklist

### Phase 0 — specs (done 2026-12-28)

- [x] Read the interim report, the course rules and the knowledge notes
- [x] Data probes on public data, performance cut at 2019-12-31 (`docs/specs/probes/`)
- [x] Prototype of the five sleeves (`probe7b.py`)
- [x] Specs 01–17 and README (`docs/specs/`)
- [x] Golden values recomputed by script (`probes/golden.py`)
- [x] `memory.md`, `progress.md`
- [x] Sign-off: the author asked to proceed independently with best judgement (2026-12-28)

### Phase 1 — data to backtest engine (done 2026-12-28)

- [x] Environment (`uv`, `pyproject.toml`, `uv.lock`), `config.yaml`, seeds, solver wrappers (16)
- [x] Download and freeze the data with a manifest (01)
- [x] Panel, calendar, excess returns, roll repair; golden tests (01)
- [x] EWMA volatility with floor, shrunk correlation (02)
- [x] Five sleeves, scores, holdings (03–08)
- [x] IC and alpha (03)
- [x] Scenarios and sampling (09)
- [x] Limits and costs (10)
- [x] B1 and the backtest engine; identity, reconciliation and no-look-ahead checks (14)
- [x] **Gate:** golden tests of 01–10 and 14 pass; B1 runs through 2013–2019

### Phase 2 — two-stage and chance-constrained models (done 2026-12-29)

- [x] Two-stage LP; variants MV, static, WS; golden table (12)
- [x] Chance-constrained model, Forms A and B; golden table (11)
- [x] B2 and B3 (14)
- [x] E0, E2a, E1, E2c, E2b, E2d, B3 and CC grids: code, quick runs
- [x] Full validation runs of these experiments (2026-12-29)
- [x] **Gate:** WS ≤ RP ≤ EEV on every week (all 365); N, λ, λ_mv, ε selected

### Phase 3 — multistage, final run, report

- [x] Tree, extensive form (13)
- [x] Farmer problem: extensive form, progressive hedging, SDDP agree (13)
- [x] E3a, E3c, E3b: code, quick runs
- [x] SP-MS in the backtest
- [x] Tables, figures, README with the script map, notebook, `CODE_STRUCTURE.md`
- [x] Full runs of E3b, E3a, E3c, E4 validation (2026-12-29)
- [x] Author's decisions on §2 item 5: E3c at λ_ms = 0 (I21), grids kept (2026-12-29)
- [x] `results/selected.json` frozen (2026-12-29, code 0aa32f0d7ce9)
- [x] **The single test run** (E4), then the report step again (2026-12-29; first attempt stopped, I22)
- [x] Report drafted in `reports/` (now 15 body pages, 18 with references and AI declaration)
- [x] Final check of all the files (2026-12-29): formulas, numbers, code, documentation; two more checks run
- [x] Second final check with another model (2026-12-29): the same, and the code written at the first check; one more check run
- [x] Details of every reference with a DOI compared with Crossref (2026-12-29)
- [ ] Report read and edited by the author; placeholders filled (read: the author's statement of 2026-12-29, for the
      version pushed as 93f1b97; still open: the placeholders and the author's own edits, to merge)
- [x] AI declaration drafted from §7 below (one line left to the author)
- [ ] Submission checklist of spec 17 item 8

### Phase 4 — demo app (Streamlit, GitHub Pages); not part of the graded report

Specs: `docs/specs/18`–`21`. Architecture: `docs/architecture-app.md`. Plan with the acceptance checks of each
milestone (M0–M9) and the rules for building: `docs/plan-app.md`. Read them before touching `app/`.

- [x] Feasibility probes: the frozen package in the browser runtime, week-by-week backtest, routing (2026-12-29)
- [x] Specs 18–21 drafted, three desks consulted (2026-12-29)
- [x] Specs signed off by the author (2026-12-29: strict data policy, address in this repository)
- [x] Architecture note and plan with acceptance checks written (2026-12-29)
- [x] Plan signed off by the author (2026-12-29); allowed: a commit and a push to `main` at the end of each milestone
      once its checks pass, and to run through M0–M9 without waiting
- [x] M0 Deployment path with a first app of two pages: site builder, stand-in server, browser test, workflow,
      122 tests (2026-12-29; acceptance list in §5)
- [x] M0, last line: the author switched Pages on; the public address was checked with the browser test
      (`node app/tools/e2e.mjs --base https://weyoweyo.github.io/IFT6512-Projet-Final/`): 66 of 66 checks in Chrome, Firefox
      and WebKit (2026-12-30, commit `6d778f0`)
- [x] M1 Results bundle and contract tests: 49 files, 3.4 MB, built by a script and checked against the report
      (2026-12-29; acceptance list in §5)
- [x] M2 Charts and the minimum tear sheet: Scoreboard, Performance, Costs and trading, Risk and limits
      (2026-12-29; acceptance list in §5)
- [x] M3 The other four result pages: Books and attribution, Stochastic programming, Algorithms, Reliability
      (2026-12-29; acceptance list in §5)
- [x] M4 Decision store and engine adapter: 24 stored weeks, the study's books found again exactly, also in the browser
      (2026-12-29; acceptance list in §5)
- [x] M5 Section 1: thirteen pages, the seven method cards in twelve parts, every formula compared with the report
      (2026-12-29; acceptance list in §5)
- [x] M6 Decision lab and saved variants: a week solved with the visitor's settings, 18 saved backtests compared
      (2026-12-29; acceptance list in §5)
- [x] M7 Backtest lab: any months of 2013 to 2019, any method, the visitor's settings beside those of the study; on a machine
      with the data, or in the browser with the visitor's own file (2026-12-30; acceptance list in §5)
- [x] M8 Adversarial review: four planted faults caught, one blocking finding and ten others repaired
      (2026-12-30; list in §5)
- [x] M9 Release: the site tested in the engines of Chrome, Firefox and Safari, the checks run in a fresh copy of the
      repository, the documents brought up to date (2026-12-30; list in §5)
- [x] M10 A Chinese version and a switch between the languages, asked for by the author on 2026-12-30: tested, published,
      the public address passes 78 of 78 checks in the three browsers (list in §5). Memo: `docs/specs/22-app-language.md`

## 4. Implementation decisions (first version, 2026-12-28)

Taken by the assistant on the author's instruction to use its best judgement; each can be
reverted (before the freeze; since then they are fixed). D21 is a design decision; I1–I26 are
implementation choices, or resolutions of ambiguities found by an audit of the specs.

| # | Decision | Why |
|---|---|---|
| D21 | λ_ms is selected together with H in E3b, on {0, 0.01, 0.02, 0.05}; ties to the smaller H, then the larger λ_ms. E3b therefore runs before E3a and E3c (scripts 20, then 21) | At the fixed λ_ms = 0.05 of spec 13 the root decision is all cash on every date tried, so SP-MS would be an empty book |
| I1 | HiGHS dual simplex for every LP; interior point only on request, and then always with crossover (`solver.ipm_min_scenarios` = 10⁶). Deviation from spec 12 §9 | On the 1,372-scenario pool LP of 2013-01-02 the interior point without crossover stopped with status Unknown 8.6 bp above the optimum (24 s); dual simplex was optimal in 12 s |
| I2 | Progressive hedging solves all paths as one block-diagonal QP and reuses the Clarabel solver between iterations (only P and q change) | Same iterates as one QP per path; far less set-up time |
| I3 | E0 runs first and uses the B1 validation book; plain minimum of the tick loss (no one-standard-error rule) | B1 needs no scenario settings, so E0 does not depend on later choices |
| I4 | CC uses N = 250 (`saa.n_chance`), not the N of E2a | The MILP size; spec 11 |
| I5 | SP-MS: its own α (sleeve weights from the tree root, D15) and leverage cap; its limit usage is recorded against the fund limits | Comparable breach statistics across methods |
| I6 | SP-MS drift between decisions uses the realized decision-to-decision sleeve returns (point in time) | No use of the holding-week return before it is known |
| I7 | Sleeve transfer costs κ at the fund NAV of $100M | Same cost scale as the instrument-level models |
| I8 | The weekly sample of every method uses the seed labels (date, "weekly-sample", 0, N) | The same scenarios for every method in a week (common random numbers) |
| I9 | B2's σ̄ is the mean multiplier of the weekly sample | B2 sees the same sample as SP |
| I10 | Outcome sets: 4 + 4 by next regime; when one regime has more draws, calm gets the larger share | Spec 13 shapes for H ≠ 3 |
| I11 | PH status: Converged (criterion ≤ 1e-5 and gap ≤ 0.1%·max(1, |v*|)), Wrong (criterion met, larger gap), Limit (iteration limit, NA violation ≤ 1e-3), Infeasible (otherwise or solver failure) | Spec 13 names statuses without exact rules |
| I12 | Fallbacks: if no N meets the E2a gap rule, the most accurate N that meets the time rule (else the smallest N); if no ε is admissible, the smallest ε; an outcome set still with an arbitrage after 50 redraws is kept with a warning | Experiments must always return a value; each fallback is recorded in its `choice.json` |
| I13 | Breach tolerance 1e-7 on limit usage | Solver tolerance is 1e-8 |
| I14 | For λ = 0 the reported η is the VaR of the loss | η is not determined by the LP at λ = 0 |
| I15 | Calm dates use the years 2013–2018 (12 dates); Table 1 (instruments) added | Spec 15 lists 12 calm dates |
| I16 | The last test execution day is 2026-10-22 (its holding week ends 2026-10-29); the decision of 2026-10-28 has no complete week and is not traded | Spec 15 counts |
| I17 | Raw data not committed to git; only `MANIFEST.json` with hashes | Yahoo's terms restrict redistribution; the hashes let anyone check a new download |
| I18 | `costs.cost_multiplier` (E5) also scales the short-ETF fee | "Costs × 2" should double every cost |
| I19 | Gaussian ranks round their inputs to 12 decimals, so values equal up to floating-point error tie | Spec 07 case 4: exactly opposite ranks must give every score 0; without rounding, noise of 1e-17 was ranked |
| I20 | A Jupyter notebook runs the end-to-end workflow (spec 16 had preferred scripts only); it calls the package functions only, and the scripts remain | The author's request |
| I21 | E3c builds its trees at λ_ms = `experiments.e3c_lam_ms` (0), not at the selected λ_ms (2026-12-29) | At the selected 0.05 the root was all cash on every tree, so Figure 4 showed nothing; the author chose λ_ms = 0. E3c selects nothing. The λ_ms = 0.05 outputs are kept in `results/e3c_lam_ms_0.05/` |
| I22 | Bug fix: SP-MS stores `ms_j` as a Python int, and `decision_sleeve_returns` casts its indices to int (2026-12-29) | The first test attempt stopped: `ms_j` was an `np.int64`, saved by `json.dumps(default=str)` as the text "660", so the hand-over from validation to test failed. Regression test `test_sp_ms_state_survives_the_hand_over` |
| I23 | The report's tables and figures are written by `scripts/91_report_tables.py` and `scripts/92_report_figures.py`, outside `src/` (2026-12-29) | A change in `src/` changes the code version; the report-only changes (no title inside the figures, labels that do not overlap, stress shading of the test in Figure 5) must not. A change to `report/figures.py` made after the test was reverted, so the code version is again the frozen 8f17b30aafa2 |
| I24 | The notebook writes each run to a new folder `runs/<date>_<time>/`; `scripts/run_folder.py` redirects the output paths of `spmm` from outside `src/`, in worker processes too (2026-12-29) | The author's request: a run must not overwrite `results/`. Editing `src/` would change the frozen code version. The test period is replayed only on request (`RUN_TEST`), and only with the submitted settings |
| I25 | Two checks added at the final review, after the test run: E3a at λ_ms = 0 (`scripts/22_e3a_lambda0.py`) and *draws* (`scripts/23_random_draws.py`: other seeds, trees at the setting of SP-MS, thin trees, costs inside the sleeves). Validation dates only; they select nothing; 20 more lines in the ledger with the tag `draws` (2026-12-29) | On the trees of Table 8 the best plan is all cash, an easy answer, and every result rested on one random draw. The report says that these checks came after the test |
| I26 | The two missed contract changes (ZN and ZB, December 2013 and September 2015) and the Bank of Japan table that stops in January 2025 are reported and measured, not corrected (2026-12-29) | They were found after the test run. A correction would change the data of the frozen study and need a second test run |
| I27 | The adaptive penalty rule of `models/ph.py` differs from Zehtabian and Bastin (2016) in two tests (the mean without the absolute value in Step 1; Step 2 skipped at the first iteration). It is reported, not corrected; `scripts/24_ph_published_rule.py` runs the 24 adaptive runs of E3a with the paper's tests, outside the package. Table 8 and Figure 3 keep the runs of the package (2026-12-29, second final check) | Found after the test run: `src/` must stay at the frozen version. The report draws a conclusion about the rule of that paper, so the conclusion had to be tested with the rule as published. It holds: the six wrong stops with the CVaR term remain |

Other notes:

- E3b uses a one-day state look-ahead exactly as spec 15 defines it (the sleeve-level simulation
  applies the root decision to the realized week); it is a stand-alone experiment, not part of E4.
- Risk: E2a at λ = 0.05 may be uninformative if most dates have v* = 0 (empty book). In the quick
  run the mean-matched v̂ was 0 at λ = 0.05. Check on the 24 dates in the full run; if so, report
  E2a at λ = 0 as well. (Outcome: v* = 0 on the 24 dates, as feared. The report says so in Section 5.3 and gives
  the plain sample beside the mean-matched one.)

### App decisions (demo app, from 2026-12-29)

Choices made while building the app that the specs 18–21 and the plan did not settle, or where the build
differs from them. The author can revert each one.

| # | Decision | Why |
|---|---|---|
| P1 | A module `spmm_app/wiring.py` creates the adapters; pages ask it for a port. It is the only module that names `engine` or `bundle` (tested) | Memo 21 lists the layers but not where the adapters are created. One place keeps pages testable and the research package behind one door |
| P2 | Two wheels are shipped with the site in `app/site/wheels/` (python-multipart 0.0.37, Apache-2.0; itsdangerous 2.2.0, BSD-3-Clause), unchanged from PyPI, each checked against its published SHA-256 by the build | Found by the browser test: Streamlit needs them, the Pyodide release does not hold them, so the browser took the newest version of each from PyPI at every visit. Memo 21 promises exact versions and no host but the CDN |
| P3 | `version.json` holds the time of the commit, not the time of the build | Memo 21 says "build time". With no clock read, two builds of one commit give the same bytes (tested) |
| P4 | The stamp at the foot of a page is drawn first and placed last; a message before a slow call is shown by a run that stops, and a timed fragment brings the next run (`views/frame.py`) | Measured in the browser: Streamlit draws nothing after a stop, and a plain rerun starts before the browser has painted. The plan's rule "the message is drawn in the rerun before the call" was not enough |
| P5 | The workflow publishes only when GitHub Pages is on with "GitHub Actions" as its source; otherwise it tests, builds and leaves a notice | No failed run (and no failure e-mail) before the author's switch |
| P6 | `app/requirements.txt` pins `altair==6.0.0` beside `streamlit==1.69.0` | The browser runtime has Altair 6.0.0; a laptop would take 6.4.0. Charts must come from the same library on both sides |
| P7 | The time budgets of `runtime.py` and the `Results` and `Backtests` interfaces of `ports.py` are written with the milestones that use them (M1, M7); at M0 `Decisions` holds the health check only | No untested code ahead of its use |
| P8 | The privacy test takes the identifiers from the machine it runs on (home folder, e-mail of the git configuration) and, if the author keeps one, from a private list outside git (`docs/private/identifiers.txt` or the file named by `SPMM_PRIVATE_PATTERNS`). It also refuses any e-mail address and any path of a home folder | The identifiers must not be written in the repository, not even in a test |
| P9 | `ruff format --check app` is part of the definition of done; the app's tests are named `test_app_*.py`; the workflow does not run the study's own tests (`check.sh` does) | One style; no clash with the names of the study's tests; the site does not depend on the study's tests, which are run on the laptop |
| P10 | The bundle's manifest holds no build time and no commit; it names each source file with its SHA-256, and the stamp of a page shows the hash of the manifest | Memo 19 lists both. With them, two builds of the same results would differ, and the hash would change without any change of a number |
| P11 | The gain by asset class and by sleeve is stored **per calendar year**, not per week as memo 19 plans | Measured: beside the weekly books, the weekly gains by class fix the weekly return of every index and Treasury future (ES rebuilt with a correlation of 0.9996) and 40% of all instrument-weeks. That is market history, which the strict data policy excludes. What stays public (NAV and weekly books) fixes 0.08% of the instrument-weeks in validation and 0.01% in the test. The page shows yearly bars anyway |
| P12 | No fixed sentence says that no Sharpe ratio differs from zero; the pages compute it from `sharpe.parquet` | The 95% interval of SP-CVaR in the test is −1.47 to −0.02, so the sentence planned in memo 19 §4 would be false. The report does not say it |
| P13 | The split of the gain by sleeve exists per year for validation only; for the test the bundle has the totals that the test run saved | A yearly split of the test needs the signals of 2020–2026, and no tool of the app opens that period |
| P14 | The variants whose book is empty every week (λ = 0.1 and 0.2) carry a flag, `always_empty`; pages print no Sharpe ratio for them | Their excess return is rounding noise (10⁻¹⁶); the saved ratios of 0.26 or −0.42 mean nothing |
| P15 | The Scoreboard has two tables that fit the page (return and risk; trading and limits), and the column "share of empty books" of memo 19 is "weeks almost in cash" (leverage below 0.1, empty books included) | Thirteen columns do not fit; and from late August 2023 SP-MS follows trees that advise almost no risk: its book is never empty in the test, but its leverage is below 0.1 in 46% of the weeks. The measure of the report (0%) would hide that. The study is unchanged |
| P16 | `app/site/index.html` answers the requests to `https://stlite.invalid/` itself | Every download button of Streamlit first asks whether its file exists; without a server this gave an error in the console for each table of a page. The files were delivered all the same |
| P17 | The page "Stochastic programming" shows one experiment at a time, chosen by a control that is written in the address (six experiments); "Algorithms" has two such controls (which comparison, which tree). Both pages are on validation dates only and have no choice of period or methods | Six blocks of question, answer, charts and tables on one page are too long to read, and a link can now point at one experiment |
| P18 | The caption of the test period reads "Every setting was frozen before these years were used, and none was changed afterwards", not "run once" | The report itself says that a first attempt stopped on a fault and that the test was run again with the same settings; "once" would be wrong |
| P19 | Beside the paired tests, the Reliability page shows the p-values without and with the correction, and says how many of the 21 differences fall below 0.05 before it (3 in the test) | The report gives the corrected result only; a visitor who computes one pair would otherwise think that the page hides it. The conclusion is that of the report: no difference is significant |
| P20 | The decision store leaves out the days of the scenario draws, which memo 20 §3 lists | Measured: the 9,600 stored draws use 2,334 different days, and their weeks cover 85% of the trading days of the pool. With the days, rescaled weekly returns would become a dated history; no model reads them. What remains was measured too: on the 24 dates, the books, the sleeve portfolios and their returns fix 1 of the 720 instrument-weeks. Two limits of this, for the record: the half-spread and fee per unit follow from the price of the day, so the price level on the 24 dates can be worked back; and somebody who has the VIX history and the study's code can compute the days of the draws again. Both inputs are in the memo that the author approved |
| P21 | `engine.py` became the package `engine/` (health check, settings, stored week, history); it is still the only part of the app that imports `spmm` | One file of 500 lines would mix three subjects; the rule test checks the package as it checked the file |
| P22 | Only the cost per unit and the draw of the scenarios are written again; limits, covariance, tree and models are the study's own functions, given a stand-in market. The previous allocation of SP-MS is stored already drifted, and the study's drift is asked for a span of zero days | Memo 20 planned three pieces of glue. Fewer copies, fewer places where the app and the study can differ |
| P23 | The sleeve weights q of the lab multiply the skill estimate IC of each sleeve | Equal to `alpha(weights=q)` for every method, and the tree of SP-MS follows. B1 uses no forecast and does not react |
| P24 | Books found on another machine or in the browser are compared by the largest difference of a position (at most 10⁻⁹ of NAV), not by a digest | Two processors may differ in the last digit of a number, and then every digest differs. The tolerance is stricter than any use of a book. One exception, stated in `test_app_store_cc.py`: the search of CC stops at any book within 0.01 bp of NAV of the optimum (the default absolute gap of HiGHS, 10⁻⁶; the study sets only the relative gap, 0.01%), and GitHub's processor stops at a neighbour in one of the 24 weeks, 2018-01-03 (a position differs by 0.0011 of NAV; its value is 0.0008 bp higher). There, the value of the book must agree within that gap, its rate of breaches must stay under ε and its limits must hold; on the kind of machine that ran the study the 10⁻⁹ still applies |
| P25 | The store also holds what the Methods page says about the 24 saved weeks: use of the limits, loss by scenario, limits broken by scenario, and the parts of the objective (`lab/explained.npz`, `lab/terms.parquet`) | The page opens without a solver. Nothing new is given away: every number follows from arrays already in the store and the public code, and a test finds them again |
| P26 | Section 1 differs from memo 18 in five small things. The kernel figure shows the four candidates for b together, with a slider for today's VIX. The stages of a method are boxes in the order of time, not a drawn time line. The page on the algorithms is called "Solving the tree", because the results section has a page Algorithms. Long tables are boxes that stack on a phone. Nine values that the bundle cannot give are in `quoted.FROM_REPORT`, each with the words of the report that hold it | The four curves answer "how narrow is 0.15?" at a glance; the rest makes the pages readable on a phone. A test looks up the nine values in `reports/main.tex` |
| P27 | The rule of memo 18 §7 against "best" and "beats" is now a test on every text of the app, and the results pages of M3 were changed where they broke it. "Beats luck" (reliability) became "Above luck", explained as 1 minus a p-value and no longer as a probability | The rule existed on paper only, and four texts of M3 broke it. A p-value is not the probability that a method has skill |
| P28 | The decision lab starts from the study's own book of the week; cash is the other choice (memo 20 §4 said cash first) | From cash SP-CVaR holds nothing on all 24 dates and SP-MS on 21, so the first click of a visitor would show empty books. A week without a stored book starts from cash and says so |
| P29 | Each method receives only the settings it reads, and the page names the settings that no chosen method reads | Otherwise a change of λ would present the unchanged book of B2 as a new answer. A test tries every method with every control |
| P30 | Every book of the lab, SP-MS included, is judged with the fund's forecast and the study's recourse problem. The Methods page keeps the view of each method's own model | Two books can only be compared on the same losses. SP-MS plans with a forecast of its own (sleeves weighted by the tree), so its loss differs between the two pages; both say which view they show |
| P31 | Not offered: the bandwidth b, the half-life τ and new draws of the scenarios (memo 20 listed the first two for a machine with the history). Added: four examples that fill the form and solve with one click, and all settings in the address, so a link reproduces an answer | b and τ change which days are drawn, which the store cannot follow; the examples show in one click what the sliders are for |
| P32 | The visitor gives one file, `panel.parquet`; the signals are computed again from it (0.5 s on the laptop, 7 s in a browser). Memo 20 asked for two files | One file cannot disagree with itself. A file that is not the panel, or that does not reach the end of 2019, is refused in words; other numbers in it show up in the comparison with the saved run (P33) |
| P33 | Every method runs twice on the same weeks, with the visitor's settings and with those of the study, except when both are equal. When the reference covers a saved run from its first week, the page says whether the two agree, week by week | A backtest alone invites a wrong reading. The comparison with the saved run shows the visitor that the page runs the study's code |
| P34 | Windows of 52 weeks or less: no Sharpe ratio, no volatility, and returns, costs and turnover over the window, not per year. An annual return of a loss of 9% in 12 weeks is a number that nobody earned | Memo 20 asked for the label "mechanics only"; the first pictures of the page showed that annual numbers contradicted it |
| P35 | The deflated Sharpe ratio counts the 47 trials of the study plus the distinct settings of the session. Another window is another setting; the same run again is not; a reference is never counted | Choosing the weeks is choosing too |
| P36 | In the browser CC uses Form B for both runs, and a job longer than 5 minutes is refused with its estimate. The estimate uses one measured time per method, not one factor for all | SP-MS is 1.5 times slower in the browser than on the laptop, SP 4 times: one factor refused jobs that were short |
| P37 | The bundle holds the books as means over four weeks, in whole hundredths of the NAV, not week by week as memo 19 plans; the past commits were cleaned of the weekly file, with the author's agreement (2026-12-30) | Found at the review (M8): the strict data policy did not hold for the weekly books, and the figure of 0.08% in P11 came from a test that was too narrow. The build now tries to work market returns back from the books and stops if it can (`app/tools/market_history.py`): 0.0% with the new file |
| P38 | A session of the backtest lab is one value (`services/bench.py`): plan, job, answer, ledger, finished runs. Every step gives a new one and the page stores it at once. One rule for the ledger: "end" with its score for a run that came to its end, "failed" or "cancelled" for the others | Kept apart, these parts could disagree: a second press of Run showed no answer, and a finished run lost its line when another one failed (review) |
| P39 | In a window of n weeks the variance of the study's trials is scaled by 364/n. The page prints a second number for settings that have nothing in common (variance 1/n), and counts the windows that were looked at | Ratios spread more over a short window: over 2015–2016 the highest of 48 settings without skill reaches 0.98, or 1.61 if they are unrelated, not the 0.52 of the whole period |
| P40 | "The smallest ratio that these data can tell from zero" is now given at a power of 80%, (1.645 + 0.842)·√(52/n): 0.94 for 364 weeks, 2.5 for one year | The former 0.62 is the threshold of the test itself: a true ratio of that size is missed half of the time |
| P41 | On a laptop the server listens on `localhost` only, and its welcome message is off (`app/.streamlit/config.toml`); the site builder leaves these options out | By default Streamlit serves the page to the whole network and asks an outside service for the address of the machine; with a coding agent on the machine it also covers the title of the page with an offer to write files into the project |
| P42 | The English text is the key of its translation, and the Chinese texts are Python modules (`content/zh/`) that only a Chinese reader loads. The controls keep their English values | No second copy of the pages: both languages run the same code and read the same numbers. A text that changes in English loses its key, and a test names it |
| P43 | Downloads, the stamp of the results, the diagnostics and the references stay in English in both languages | They are read by programs or compared between machines; the columns are the names of the code and of the report |
| P44 | The address is written only when the language or the page changes; a control of the address is declared with `show.linked` | Written at each run, the language wiped the last choice of the visitor from the address in WebKit (16 of 24 switches; 0 of 24 since) |
| P45 | `check.sh` runs four test files at a time, no longer all of them; the limit of the GitHub job goes from 20 to 30 minutes | With three more files, the machine was so busy that a solve of CC reached its time limit in a test that compares books |
| P46 | In the browser test, the message that announces the slow method may take 180 s to come, no longer 90 s; the times are printed | It comes once six methods are solved. The first GitHub run of M10 failed there: seven tabs share four processors |

## 5. Log

### 2026-12-28 (day)

- `.gitignore` created for `.agents/`, `.claude/`, `.DS_Store`. The author later added `docs/`.
- Read the interim report, the course rules and notes, and the finance notes.
- Wrote and ran 15 probe scripts on public data (coverage, roll jumps and their repair, bill rate,
  calendar, regimes, liquidity, carry inputs, scenario drift, volatility floor, prototype of the
  five sleeves, ex-ante calibration of the forecast scale, limit usage of the equal-risk book).
- Wrote specs 01–17, the index with decisions D1–D20, and the probe index; `memory.md`, this file.

### 2026-12-28 (evening and night) — first implementation

- Environment with uv (Python 3.12.13, `uv.lock`); package `spmm` under `src/` in ten layers
  (`CODE_STRUCTURE.md`); `config.yaml` holds every parameter.
- Downloaded and froze the data; built the panel.
- Implemented specs 01–17: data, risk, five sleeves, signals, scenarios, limits and costs, the
  chance-constrained, two-stage and mean–variance models, the scenario tree, the multistage model
  with extensive form, progressive hedging and SDDP, the farmer problem, the baselines, the
  backtest, the measures, the experiments E0–E5 with the ledger and the frozen-settings guard,
  tables and figures.
- An independent audit of the specs (second agent) found 40 ambiguities; resolutions are I3–I16.
- Tests: 114 (golden cases of every spec and the honesty checks). Writing them found two bugs,
  both fixed: the signal cache stored the date index without its unit (dates came back as 1970;
  only the E3b date column used them) and the floating-point ties of I19.
- 16 scripts with `--quick` and `--processes`; `run_all.sh`; the notebook; `README.md` with the
  environment instructions and the script → table/figure map; `data/NOTES.md`.
- Quick end-to-end run of the notebook: 154 s, no error. Full validation not run.
- Lint: ruff check and format clean.
- Commit 8a29945 pushed to `origin/main`.

### 2026-12-29 — full validation run

Ran every step of `scripts/run_all.sh` except `30_select.py`, with 6 processes, from 07:45 to
09:10 (1 h 26 min): E2a 31 min, grids 18 min, E3a/E3c 20 min, E4 7 min, the rest under 6 min.
No error. Logs in `results/logs/`. The author also ran the notebook in full mode during the run
(E0 again at 08:24, then E2a interrupted): E0 rewrote identical files, `selected.json` got a
duplicate b/τ history entry, the ledger two B1 lines. No result changed.

Selected (not frozen): b = 0.15, τ = ∞, N = 100, Form A, admissible ε {0.01, 0.05, 0.10},
λ = 0.05, λ_mv = 2, ε = 0.01, H = 4, λ_ms = 0.05.

E4 validation, 2013–2019 (net return a year, volatility, maximum drawdown, Sharpe):

| | B1 | B2 | B3 | CC | SP | SP-CVaR | SP-MS |
|---|---|---|---|---|---|---|---|
| Net return | −1.5% | −3.2% | +1.9% | −1.6% | −3.3% | −1.8% | −2.1% |
| Volatility | 5.4% | 23.9% | 11.6% | 22.4% | 23.9% | 3.5% | 6.3% |
| Max drawdown | 19.6% | 58.4% | 31.0% | 48.8% | 58.4% | 20.4% | 22.8% |
| Sharpe | −0.39 | −0.04 | 0.16 | 0.01 | −0.05 | −0.68 | −0.42 |

Findings (checked; none is a code bug):

- **The sleeves lost their edge in 2013–2019**: gross Sharpe 2008–2012 → 2013–2019: BETA
  0.85 → 0.16, TREND 0.82 → 0.07, CARRY 1.48 → −0.60, COUNTRY 0.51 → −0.17, SECTOR −0.11 →
  0.13. Only B3 ends above 100. Sharpe ratios of ±0.2 over 7 years are within one standard error
  (about 0.38): validation cannot rank the methods with confidence. Say so in the report.
- **The score S jumps at a zero mean by design** (D17: m/C when m ≥ 0, m·C when m < 0), so any
  candidate with a positive validation mean beats all others. That is why λ_mv = 2 and ε = 0.01
  win (the only positive means). With all means negative (E3b), S prefers the smallest loss.
- **VSS ≈ 0 for the risk-neutral model at every fund size** (median 7e-13 bp, mean 0.004 bp; at
  $5B 3e-13 bp): with mean-matched scenarios the linear objective depends only on the mean, so
  SP = B2 (identical curves in Figure 5). With the CVaR term VSS_λ ≈ 15 bp. EVPI ≈ 750 bp.
  WS ≤ RP ≤ EEV every week.
- **E2a is degenerate at λ = 0.05**: mean-matched v̂ ≈ 0 (empty book) for every N, so N = 100 is
  chosen by the rule. The plain scheme shows the SAA bias falling with N: −40.7 bp at N = 100,
  −14.3 at 250, −3.7 at 500, −0.37 at 1000, −0.02 at 2000 (the risk noted in §4).
- **E3c is degenerate at λ_ms = 0.05**: on the 12 dates (H = 3) the root is all cash on every
  tree except one of 2014-01-08 (239 of 240 trees). Figure 4 showed nothing. **Rerun at λ_ms = 0 (I21, 11 s)**: the
  root holds one sleeve on 9 of 12 dates (TREND at 2.6–3.4 × wealth on 8, SECTOR 1.8 on
  2016-01-06; a linear objective picks a corner) and is all cash on 2017-01-04, 2018-01-03 and
  2018-12-26. The same set is held on all 20 trees of every date; the weights vary by about 1%
  (sd 0.01–0.04) and the value by ±0.003–0.13 bp (95% half-width): the 512-path trees are stable.
  Report rebuilt; 114 tests pass, ruff clean. Figure 4 lists the dates in config order (calm
  dates, then stress dates), not by date.
- **Code version**: the validation runs carry 0389639ebb26 in the ledger; I21 changed
  `config.yaml` (one new key), `experiments/e3.py` (E3c only) and `report/figures.py` (Figure 4
  title), so the code version is now 0aa32f0d7ce9. Nothing used by E4 or by any selection changed;
  the freeze will record the new version and the test run must use it.
- **E3b**: H = 1 is all cash for any λ_ms > 0; H = 2 at 0.05 also; H ≥ 3 holds sleeves. D21's
  premise (root all cash at 0.05) holds at H ≤ 2 only. Selected H = 4, λ_ms = 0.05 (least loss).
- **E1**: out-of-sample breach rates below ε (0.4%, 1.9%, 3.9% for ε = 1%, 5%, 10%): conservative.
- **B1 runs at 5.4% volatility, not 10%**: the capital row binds (usage 0.90 of 0.90), the cut
  divides the book by 2.1 on average (as in `memory.md` §6). Its target exceeds a limit in 65 weeks
  (up to 5%) because the trade cap v̄ stops it from moving back inside after drift: by spec 14.
- **breach_freq** counts weeks whose drifted book x0 is over a limit at the decision: B1 49%
  (capital row), SP 42%, CC 10%, SP-CVaR 3%. Methods that sit on a limit drift over it.
- **PH (E3a, 4 dates, 512 paths)**: converges on 2018-01-03 and 2018-12-26 for ρ ≥ ρ_ref (58–180
  iterations, gap < 0.001 bp), and on 2015-08-26 with the fixed 10ρ_ref (244 iterations); on 2013-01-02 and
  2015-08-26 the adaptive rule stops 22–57 bp away (status Wrong: the penalty grows by 10⁴ to 10⁶ and
  forces consensus too early, Figure 3), fixed 0.1ρ_ref
  never reaches non-anticipativity in 500 iterations (Infeasible). Large trees (1,728 and 4,096
  paths): adaptive PH Wrong (29–57 bp). SDDP converges on all 8 trees in 14–34 iterations and
  under 3 s; the extensive form solves 4,096 paths in 11–17 s.

### 2026-12-29 (afternoon) — test run and report

- E3c rerun at λ_ms = 0 (I21); grids kept; settings frozen at 14:38 UTC.
- **First test attempt** stopped on SP-MS (`IndexError`; cause and fix in I22). Its outputs moved
  to `results/e4/test_attempt1/` with the first `selected.json`. Re-froze at 14:49:36 UTC (code
  8f17b30aafa2, same settings) and ran the test: exit 0 at 14:57:24 UTC. The daily NAV of B1, B2,
  B3, SP, SP-CVaR and CC is identical to the first attempt (largest difference 0.0).
- **Test results 2020–2026** (net return per year, volatility, Sharpe, max drawdown): B1 0.4%,
  6.8%, −0.31, 22.6%; B2 0.5%, 26.8%, 0.05, 54.5%; B3 4.0%, 10.6%, 0.16, 24.8%; **CC 8.6%, 21.8%,
  0.36, 41.4%**; SP 1.1%, 26.6%, 0.07, 54.4%; SP-CVaR 1.9%, 1.3%, −0.75, 6.4%; SP-MS 0.9%, 11.0%,
  −0.12, 27.4%. 70 of 356 test weeks are stress weeks (20%). Weeks starting above a limit: B1 48%,
  B2 41%, SP 36%, SP-MS 6.5%, CC 6.2%, B3 3.4%, SP-CVaR 0%. CC's realized breach rate: 3.0%
  (validation), 1.4% (test), target 1%. In 2022 CC +13.0% and SP-MS +12.7%; B1, B2, B3, SP lost
  6–12% (weeks *decided* in 2022; the report gives the calendar year: CC +10%, SP-MS +13%, B1 and B3 −6%,
  B2 −17%, SP −18%). SP-MS held almost only cash from 2024 (leverage about 0.04).
- **Report** in `reports/` (Overleaf folder: `main.tex`, `references.bib`, `tables/`, `figures/`):
  written in plain English after the style of the interim report; 10 tables, 5 figures; body 12
  pages, 15 with the references and the AI declaration. Table bodies by `scripts/91_report_tables.py`,
  figures by `scripts/92_report_figures.py` (I23). Compiled locally with Tectonic 0.17.0 (installed
  with Homebrew for this; `brew uninstall tectonic` removes it): no warning, no overfull box. The
  compiled PDF is `reports/main.pdf` (git-ignored; do not upload it to Overleaf); an earlier copy is
  `results/report_draft.pdf`. README Section 6 maps the numbers of the report to the scripts.
- **Git**: commit 2b97603 (76 files, scanned for personal data: none) pushed to `origin/main`. The
  notebook was left out on purpose (only `QUICK = False` and outputs had changed).
- **Report, method names** (the author's request): every method is named in full where it is
  introduced and where the results discuss it, with its code in brackets: B1 equal-risk rule, B2
  mean-value model, B3 mean–variance model, CC chance-constrained model, SP risk-neutral two-stage
  model, SP-CVaR two-stage model with CVaR, SP-MS two-stage model guided by the multistage model.
  Table 3 has a Name column; Table 10 and Figure 5 captions give the names. Body now 13 pages
  (references from page 13), 15 in all (commit 835869e).
- **Report, section 2.2** (the author's request, 2026-12-29): the forecast α is now derived in four
  steps (volatility, scores with each sleeve's formula, IC, forecast) with a worked example (ES,
  2013-01-02, from the cached signals; validation date). New reference Grinold (1994), metadata
  checked on Crossref. Body now 14 pages (references start on page 14).
- **Report, new section 4.1** (the author's request, 2026-12-29): B1, B2 and B3 explained with their
  equations (spec 14 §4–5, spec 12 variant MV). The later subsections of section 4 move by one (Models 1–3
  are now 4.2–4.4). The short fee f, charged by the code but missing from the printed B3 and Model 1
  objectives, was added.
- **Notebook rewritten to reproduce the report** (the author's request, 2026-12-29): modes quick, full and
  report; Part B shows Tables 1–10 and Figures 1–5 in the order of the report, compares every table with
  the submitted one and compiles the PDF. Three faults of the old notebook, none of which touched the submitted
  results (made with the scripts): (1) it kept the default settings in every experiment instead of those just
  selected; (2) in full mode it stopped at E0 because `results/selected.json` is frozen; (3) on a fresh clone
  it did not download the data, because `MANIFEST.json` is in git.
- **Full run of the notebook** (the author's request, 2026-12-29): `runs/2026-12-29_11-30-56/` (git-ignored,
  24 MB), full mode, 6 processes, 83.6 min for the validation steps (E2a 30, grids 17, E3a/E3c 20, E4 7), then
  7.8 min for the test period, replayed with the author's approval. All 10 settings and every number of the 14
  tables equal the submitted ones (difference 0.0); the five figures are identical. Only solve times changed,
  so the rebuilt PDF (`report/main.pdf` in that folder) differs from `reports/main.pdf` in the time columns of
  Tables 4, 5 and 8 and nowhere else. The executed notebook is saved in the same folder.
- **Report, section 5.7 corrected** (approved by the author): it said that the optimal value varies "by at
  most 0.13 bp" across trees, which is the half-width of the 95% interval of the mean; it now gives the
  standard deviation across trees, at most 0.28 bp (`results/e3c/raw.csv`). Recompiled. The report copy in the
  run folder still has the old sentence.
- **Report, declaration and commit hash** (the author's request, 2026-12-29): `\commitid` is c1193ec; the AI
  declaration names claude-opus-5-6 (extension 2.1.358) as tool c, with its tasks, and says that Grinold (1994)
  was added by the tool and checked on Crossref only. The declaration now says that the test rerun reproduced the
  first attempt for the six methods that had completed (SP-MS had crashed, I22). Recompiled.
- **Second check of the full run** (the author's request): 134 raw files (CSV, Parquet, NPZ; 4.2 million values, solve
  times left out) compared with `results/` by exact equality: no difference.

### 2026-12-29 (evening) — final check of all the files

The author's request: scan the project, check every file, then improve `CODE_STRUCTURE.md`, `README.md`,
`main.tex` and `main.pdf`, all with the model claude-opus-5-6.

- **Method.** Four independent reviewers (agents, same model) read (A) the formulas of the report against the code,
  (B) every number and claim of the report against the result files, (C) the package, the scripts and the tests, (D) the
  documentation, with a simulated clone. After the corrections, two new reviewers read (E) the whole report and (F) all
  the documents again: 19 and 21 more corrections. Each finding was checked again before a file was changed.
- **What holds.** The accounting, the absence of look-ahead, the models (against an independent formulation), the
  algorithms and the tables: no error that changes a result. `src/` and `config.yaml` were not touched.
- **What was weaker than the report said**, now written there: the forecast of Model 3 leaves out the trading costs
  inside the sleeves; a longer tree has fewer outcomes per node, so E3b mixes two effects; the trees of SP-MS are not
  stable (E3c had tested H = 3 and λ_ms = 0 only); the wrong stops of progressive hedging come from the CVaR term; the
  results of SP-CVaR and SP-MS depend on the random draw; the repair of the futures misses two contract changes and the
  Bank of Japan table stops in January 2025 (I26).
- **Two checks run** (I25), validation dates only:
  - E3a at λ_ms = 0: SDDP finds the optimum on the four trees (8 to 29 iterations). Progressive hedging never stops at a
    wrong point; its 12 adaptive runs end within 0.006 bp (10 converge, 2 reach 500 iterations), and 3 of the 12
    fixed-penalty runs converge.
  - *Draws*: Sharpe ratio over five draws B2 −0.05 to −0.04, SP −0.06 to −0.04, CC −0.08 to 0.02, SP-CVaR −1.02 to −0.37,
    SP-MS −0.78 to −0.04 (SP-MS earned more than SP-CVaR in 3 draws of 5). At H = 4 and λ_ms = 0.05 the first decision differs
    between trees on 5 of 12 dates. With H = 2, all cash in 7% of the weeks with 8 outcomes per node, in every week with 16
    or 22. H = 3 scores better than H = 4 in the four other draws. With the costs inside the sleeves taken off the
    forecast, Model 3 holds only cash in every week.
- **Report.** Tables of notation and of fixed parameters added; sections 5.6 to 5.8, 6 and 7 rewritten; Table 9 has a
  column with the outcomes per node; Figure 4 shows both settings; Figure 5 is taller; the PDF has a title; sentences that
  said more than the results were corrected. `scripts/93_report_numbers.py` recomputes 375 numbers. 18 pages, body 15.
- **Causes corrected in the second reading.** (1) The VSS is almost zero because the loss is linear and forced trades are
  cheap, not because the scenarios are centred on the forecast. (2) Only the *adaptive* rule of progressive hedging
  stops at wrong points, and only with the CVaR term; Zehtabian and Bastin (2016) report none on their linear problems
  without a risk term. (3) The error of the forecast is not the "largest risk" of one week (the expected gain of a book is 3%
  to 6% of its weekly volatility): it matters because it repeats. (4) The fund does not borrow: its leverage comes from
  the futures. (5) Avoiding forced sales saves at most 11 bp a year. (6) Without the two missed contract changes the
  ranking by Sharpe ratio is the same, but by net return CC and B1 exchange places 2 and 3.
- **Documentation.** `README.md` and `CODE_STRUCTURE.md` rewritten; `data/NOTES.md` completed (flaws of the data, the
  three extreme returns and their causes).
- **Notebook.** The two checks added. Its run in "report" mode found one bug, now fixed: `report_view.py` read the
  section numbers of the submitted list as numbers and not as text, so the comparison of the quoted numbers failed.
  Measured times: quick 4.0 minutes (4 processes), report 0.3 minute. The two added checks were also computed
  with the notebook, in a copy of the full run (`runs/2026-12-29_11-30-56_plus_final_checks/`): raw files equal to `results/`.
- **Tests.** The test of the difference between two Sharpe ratios (the p-values of Section 5.8) had no check: it is now
  compared with a leave-one-out estimate in `test_sharpe_ratio_and_difference`. On the test weeks, a block bootstrap
  gives the same picture (CC against SP-CVaR 0.008, B1 0.06, B2 0.06, SP 0.07, B3 0.41).
- `01_panel.py` and the notebook now delete the signals saved from an older panel.

### 2026-12-29 (night) — second final check, with another model

The author's request: a second final check with the model claude-fable-5-2, also of what the first check wrote and
checked; correct the errors; then recompile, commit and push.

- **Method.** Five independent reviewers (agents, same model, read-only) read (A) the formulas of the report against the
  code, and `models/ph.py` against the paper of Zehtabian and Bastin (2016); (B) every number and claim of the report
  against the result files; (D) the documentation; (E) the package and the scripts behind the results; (F) the code
  written at the first final check (notebook, its two helpers, scripts 22, 23, 91, 92 and 93, tests). Each finding was
  checked again before a file was changed. Checked apart from the reviewers: the references against Crossref, the
  chapters cited of Birge and Louveaux against its table of contents, constants and problem sizes by hand, the daily
  bill rate of the public file.
- **What holds.** No wrong number in a table or in a sentence: the 375 quoted numbers and the 506 cells of the tables
  were computed again. The accounts of the seven saved validation backtests were replayed from the saved books with
  separately written code (volatility, volume, costs, NAV, measures): same NAV to within $0.000001, same measures.
  Equations (1) to (15) agree with the code. The 41 references with a DOI agree with Crossref, and the 44 entries are
  all cited. `src/` and `config.yaml` were not touched (code version 8f17b30aafa2).
- **Main finding: the adaptive rule of progressive hedging is not exactly the published one (I27).** Step 1 of the
  paper compares the penalty term with the mean over the paths of |f_s + π_s'(X_s − X̂_s)|; `ph.py` takes the mean
  without the absolute value. In Model 3 it is negative while a gain is expected, so Steps 2 and 3 are never reached.
  The code also skips Step 2 at the first iteration. The package is frozen, so `scripts/24_ph_published_rule.py` runs the
  24 adaptive runs of E3a with the paper's tests (4.4 minutes with 4 processes): with the CVaR term the six wrong stops
  remain (23 to 58 bp; the package: 22 to 57 bp) and six runs converge; without it, 11 of the 12 runs converge within
  0.006 bp and one stops 0.19 bp away (2018-12-26, start 5×; the package: 10 converge, 2 reach 500 iterations, none
  wrong). The conclusion of Section 5.6 stays, and the section now states the difference.
- **Code outside the package, corrected.** (1) `run_folder.compare_tables` judged a table with one tolerance per column
  and could answer "same" when cells differed; it now compares cell by cell (tried on changed copies; the three saved
  runs still compare equal, largest difference 0). (2) `50_e5.py --with-test` could have opened the test period: the
  option is closed. (3) `run_all.sh` would have rewritten submitted files before stopping at E0: it now refuses a full
  run where the settings are frozen. (4) Continuing a run folder with another code version is refused. (5) The
  notebook rebuilds the panel when a raw file is newer than it. (6) Scripts 23 and 93 no longer assume H = 4.
- **Tests: 116.** Two tests could not fail and were corrected: the look-ahead test compared empty books for SP-CVaR and
  SP-MS (they are now also solved with λ = 0 and λ_ms = 0, and every method must hold a book); the tree test did not
  check that the history stops before the decision. One test added: the loop copied in script 24, with the package's
  tests, gives the same iterations as the package.
- **Report.** The caution on the adaptive rule (Section 5.6); the Sharpe ratio uses the simple mean, so a positive ratio
  can go with less than cash; the scenarios were "too calm" (3.0% of breaches against 1% asked); the loss of Model 3
  with the four other draws (17 to 24 bp per week; the text gave only the draw of the study, 8.9 bp); the leverage of
  3.7 to 4.0 beside the weights of 2.6 to 3.4; the 290 bp of B1 are all its costs; the sampling of the scenarios (with
  replacement, probabilities ψ); the doubtful price of the 2-year future on 28 December 2023 (Section 6); the
  description of the adaptive rule; the declaration of AI use (tool d). `scripts/93_report_numbers.py` now writes 397
  numbers (the 375 earlier ones unchanged). 18 pages; the body ends on page 15.
- **Documentation.** Twelve small inaccuracies of `README.md` and `CODE_STRUCTURE.md` corrected; the new check, the
  rule difference and four more known weak points written in `CODE_STRUCTURE.md`; the note on the 2-year future in
  `data/NOTES.md` corrected (the fall is 0.23%, of which about 0.13% is out of line with the 5-year future).
- **Notebook.** The new check is a step of the notebook. Run again in its three modes: quick 4.3 minutes (4 processes);
  report 0.3 minute, 396 of the 397 quoted numbers reproduced (the other is a computing time) and the 14 tables equal;
  the copy of the full run continued (`runs/2026-12-29_11-30-56_plus_final_checks/`, 4.9 minutes): the new check gives the
  same file as `results/e3a_published_rule/` (times apart), 395 of the 397 numbers reproduced, none different.
- **Left to the author.** The cells of §7 that say "the author has not yet read / reviewed" can only be changed by
  the author. (Later the same night the author stated having read the report, in its earlier versions and as pushed:
  the four cells on the report were changed. The two cells on the code and on the notebook stay as they were.) `results/report_draft.pdf` and the `report/` folders of the runs hold older copies of the report: leave
  them out of the archive, or say what they are.

### 2026-12-29 (late night) — specs of the demo app

The author's request: a Streamlit application with three sections (the study explained, the results of `results/`,
a lab for the visitor's own settings), deployable under `https://weyoweyo.github.io/…`; the interim report is a
source too; section 1 must explain each method in detail, with the course skill as a source.

- **Workflow.** The `build-quant-app` skill: specs first, two sign-offs by the author before any application code.
  Three desks were consulted (system-design, buyside-quant, statistics); the hub search was not available, so they
  worked from the copied chapter briefs (grounding: skills-only, stated in each memo).
- **What was measured** (scripts and numbers in `docs/specs/probes/app/`). GitHub Pages serves files only, so the
  app must run in the browser (stlite 1.16.0: Streamlit 1.69.0 on Pyodide 314.0.8, Python 3.14). In that runtime the
  frozen package computes its own code version `8f17b30aafa2`, the seven methods give the books of this machine to
  1.5e-14, and one decision takes 0.2 s (SP), 0.45 s (SP-MS) and 8 to 38 s (CC, Form A). A first visit takes 17 to
  18 s (55 MB), a repeat visit 11 s. A backtest run one week per call of `backtest.run` equals one call and the
  saved run of the study to the cent. Page routing, reload, dark mode and downloads work behind a stand-in for
  GitHub Pages. No probe wrote into the project or read the test period.
- **What was written.** `docs/specs/18-app-content.md`, `19-app-results-and-bundle.md`, `20-app-lab.md`,
  `21-app-software-and-deployment.md`, a new last section of `docs/specs/README.md` with the decisions A1–A13, and
  `docs/specs/probes/app/`. All under `docs/`, which git ignores.
- **Open point found.** `README.md` says Yahoo's terms do not allow redistribution of the downloaded data, and a
  backtest in a visitor's browser would need that history. The specs recommend a strict policy (results and model
  inputs on 24 dates only; custom backtests in a local run) and leave the choice to the author (A3).
- **Sign-off of the specs** (the author, in the question dialog): strict data policy; the address in this
  repository; the memos approved as written. Then `docs/architecture-app.md` and `docs/plan-app.md` were written
  (ten milestones M0–M9, each with acceptance checks that are run; the rules for building, with the
  research-integrity block of the workflow).
- **Not done.** No application code; no change to `src/`, `config.yaml`, `results/` or the report; nothing
  committed or pushed. GitHub Pages is not enabled.

### 2026-12-29 (late night) — demo app, milestone M0: the deployment path

Sign-off of the plan by the author (question dialog): the plan approved; a commit and a push to `main` at the end
of each milestone once its checks pass; run through M0 to M9 and stop only for the Pages switch and for the
findings of the review (M8).

- **Written.** `app/`: the entry point; the package `spmm_app` (`paths`, `runtime`, `ports`, `engine`, `wiring`,
  `services/diagnostics`, `content`, `views/` with the menu, a first Overview and the About page with its
  Diagnostics block); `site/` (templates of the page and of the redirect, two shipped wheels); `tools/`
  (`build_site.py`, `serve_site.py`, `e2e.mjs`, `check.sh`); `tests/` (122 tests); `app/.streamlit/config.toml`
  (one theme for both runtimes). `.github/workflows/app.yml`. Two lines in `.gitignore`. The rules of the plan in
  `memory.md` §11. Nothing under `src/`, `config.yaml`, `pyproject.toml`, `uv.lock`, `results/` or `reports/`
  changed.
- **Acceptance list of M0, as run** (`bash app/tools/check.sh`, all six steps pass):
  - `uv run pytest -q`: 116 pass. `code_version()`: 8f17b30aafa2.
    `git diff --stat b0e881e -- src config.yaml pyproject.toml uv.lock`: empty.
  - Tests of the app: 122 pass. `ruff check app` and `ruff format --check app`: clean.
  - `build_site.py` writes `dist/` with `index.html`, `404.html`, `.nojekyll`, `version.json`, one archive
    `app-<hash>.zip` (0.12 MB, 72 files: the app, the 51 files of `src/spmm`, `config.yaml`, `data/static/`,
    `results/selected.json`) and `wheels/`. Two builds give the same bytes.
  - Browser test (headless Chrome, the built site behind the stand-in server, under `/IFT6512-Projet-Final/`):
    22 checks pass (23 with `--shots`, which adds the check of the dark theme). First page after 15.0 to 16.6 s; the menu opens `/about`; a reload on `/about` returns to About
    (9.4 to 11.9 s); a link with a query keeps it; an unknown page name opens the first page. In the browser:
    Python 3.14.2; the code version computed there is 8f17b30aafa2; HiGHS gives −1 for the linear program and
    Clarabel 0.25 at (0.5, 0.5) for the quadratic one. No console error, no failed request, and requests to the
    site and to cdn.jsdelivr.net only.
  - The same files as a local Streamlit server: both pages, direct addresses, the theme file read.
  - Screenshots of the two pages (light and dark, 1280 and 390 pixels wide): five of the eight looked at, no fault.
  - **Open:** the last line of the list, the public address, needs the author's switch (§2 item 7).
- **Pushed** as commit `bcabdad` ("M0: demo app, scaffold and deployment path"). **First run of the workflow on
  GitHub** (run 52651449871, read from GitHub's public interface): the job "Test and build" passes in 93 s (lint,
  the 122 tests of the app, the site build, the browser test in the runner's Chrome); the step that asks whether
  Pages is on answers no, so the upload and the job "Publish" are skipped. Nothing is published yet, as designed.
- **Found by the checks, and corrected** (decisions in §4):
  1. Streamlit's two missing dependencies came from PyPI at whatever version is newest (P2).
  2. The waiting message was not on screen during the engine check; a second fault of the same family: no stamp
     under a page that stops (P4).
  3. The built page still held the note of its template; it is now removed at build.
  4. The privacy test found its own samples and its own pattern in its file; they are now put together from pieces.
- **Limits.** The Overview is a first version with a notice that the site is being built; its text gives design
  facts only, no result. The public site is not live. Firefox and WebKit are tried at M9.

### 2026-12-29 (late night) — demo app, milestone M1: the results bundle

The author switched the assistant to model claude-opus-5-6 for the implementation (the specs and the plan were
written with claude-fable-5-2).

- **Written.** `app/tools/build_bundle.py` (reads `results/`, the log, the reference list; writes `app/bundle/`, the
  manifest last); `app/bundle/` (49 files, 3.40 MB: runs, daily accounts, weekly tables, books, attribution, yearly
  returns, Sharpe statistics, 42 paired tests, 20 experiment tables, the 14 tables of the report, five fact files);
  `spmm_app/bundle.py` (the reader: every file is compared with its hash before it is parsed); the `Results`
  interface; `services/statistics.py` (standard error and interval of one Sharpe ratio, corrections);
  `app/tools/privacy.py` (the identifier check, now shared by the build and the tests). The site build refuses a
  bundle that differs from its manifest or from the frozen settings. The stamp of a page now names the settings and
  the bundle; the Diagnostics block reads every file. `check.sh` runs its checks side by side.
- **Acceptance list of M1, as run:**
  - Two builds in a row give the same bytes for all files (`diff -r`), manifest `6af3a0d1002a`.
  - The build checks pass: the accounts of the 14 runs add up to the cent; the 434 cells of Table 8 and the three
    selection tables equal the runs; the attribution sums to the measures; dates inside their periods; 14 differences
    of Sharpe ratios with their p-values, the two smallest corrected p-values and the two cash returns equal
    `reports/tables/text_numbers.csv` to 8 digits; no identifier.
  - 3.40 MB, under the budget of 6 MB.
  - One changed byte in a table gives the named error, and the other tables still open (test).
  - `results/`, `data/processed/` and `RESEARCH_LOG.md` have the same hashes before and after the build (the build
    itself fails otherwise; also a test).
- **The checks can fail:** 13 single changes in a copy of the bundle, with the hashes made right again, are each
  caught by the check meant for it (one dollar in a cost, 10⁻⁶ in a ratio, one date in 2020, …).
- **In the browser:** the 49 files are read by the older pandas 3.0.2 and pyarrow 22 of the browser runtime. First
  page after 17.5 s (15.0 to 16.6 s at M0: the archive grew from 0.1 to 3.3 MB).
- **Found while building.** The weekly gains by asset class would have published market history (P11). A planned
  sentence was false (P12).
- **Limits.** The bytes of a Parquet file carry the version of the library that wrote it: the committed bundle is
  the one built with `uv run` (pyarrow 27); a rebuild with other versions is compared cell by cell.

- **After the push.** Commit `c31591d`; the run on GitHub (52654680295) passed its tests; the publishing job waits
  for the Pages switch.

### 2026-12-29 (late night) — demo app, milestone M2: charts and the first four results pages

- **Written.** `charts/palette.py` and `charts/figures.py` (every figure of the app: lines over time, dots with
  intervals, bars, heat tables, a bridge, a histogram, losses against VaR; each returns the chart, its table and its
  description); `services/results.py` (what the pages show, from the bundle); `views/results/` (the row of controls
  and the four pages); `tools/shots.mjs` (screenshots) and `tools/site.mjs` (shared with the browser test).
- **Acceptance list of M2, as run:**
  - `validate_palette.js`, light surface: lightness, chroma, colour blindness (worst neighbours ΔE 11.8, tritan
    5.6) and normal vision (20.5) pass; warning on contrast for four colours (2.88, 2.54, 2.05, 2.54 against 3), answered by the
    table under every chart, the legend and the names at the ends of the lines. Dark surface `#191919`: all pass (ΔE 10.1, normal 21.1).
  - Chart tests on 168 figures (two periods, three choices of methods, light and dark): one scale per axis, the
    fixed colour of each method after any filter, a legend for two series or more, a table and a description each.
  - The interval tests of memo 19 (they came with M1): identity with `sharpe_difference_test(e, −e)`, hand case.
  - The four pages render for both periods, with all methods, with one method, and with none (a message).
  - Screenshots of the built site, light and dark, 1280 and 390 pixels, looked at one by one for validation or test.
- **Faults found by looking or by the tests, and fixed.** Time charts drawn in one column (a time domain in
  milliseconds); charts by method squeezed (the height includes the axes); a shared link that kept only the last of several
  methods; an error in the console per download button (P16); a clipped row of controls; clipped legends on a phone;
  numbers that could not be read on a dark cell (the text colour is now the one with the better contrast).
- **The checks can fail.** The rule "no file is written" now lets `frame.rename(columns=…)` pass; two planted
  `Path.rename` calls show that it still catches a file. The browser test measures the width of the lines of every chart.
- **Left as it is.** On a phone, the column names SP-CVaR and SP-MS nearly touch in the table "Which limits".
- **After the push.** Commit `15dc8a6`; the run on GitHub (52659093190) passed its tests; the publishing job waits for
  the Pages switch.

### 2026-12-29 (late night) — demo app, milestone M3: the other four results pages

- **Written.** `services/books.py`, `services/experiments.py`, `services/reliability.py` (what the pages show, and the facts from
  which their sentences are computed); `charts/studies.py` (figures whose series are not the seven methods);
  the pages Books and attribution, Stochastic programming (six experiments), Algorithms and Reliability; a second
  file of tests, `test_app_experiments.py`.
- **Acceptance list of M3, as run:**
  - Page tests: the four pages for both periods, every method, every experiment, every comparison and tree of
    the algorithms, and with a damaged file. Each experiment shows its question, its chart, its table and a box
    "What the report concludes".
  - The box is checked against the report: 26 tests rebuild the sentences of `reports/main.tex` from the numbers of the
    app and look them up in the text. Among them CC against B3 in the test (+0.20, p = 0.41), the smallest corrected
    p-value (0.18) and the ranges over the five draws.
  - Screenshots looked at, light and dark, 1280 and 390 pixels.
- **Faults found by looking or by the tests, and fixed.** Planned and static backtests of the λ study exchanged (the
  flag is a word, not a yes or no); an empty column 2019 in the gains of the test (the day before the first trade);
  the book map too pale to read (full colour is now a position of 100% of NAV); iteration numbers written as "1e+2";
  legends cut on a phone; tables cut at ten rows; instruments that were never held listed with a gain of zero.
- **Learned about the study's own test.** `sharpe_difference_test` divides by n, the Sharpe ratio of the tables by
  n − 1: the difference that it returns is √(n/(n − 1)) times the difference of the two printed ratios (1.109
  against 1.108). It changes no conclusion and nothing in the report; the app shows both as saved.
- **The browser test** now opens the eight pages, and measures charts drawn on a canvas too (Streamlit does this
  above 2,000 marks); a canvas emptied but for one column, and an empty one, are both reported.
- **After the push.** Commit `2562d8d` failed on GitHub in the browser test, though it passed here. The log needs a
  login, so the test now writes each failure as a note on the run, which is public. The second run (`592d693`) named the
  cause: the check of the dark theme gave the page half a second to be redrawn. It now waits for the colour. Commit
  `a8942ff`, run 52663922263: passed; the publishing job waits for the Pages switch.

### 2026-12-29 (late night) — demo app, milestone M4: the decision store and the engine

- **Written.** `app/tools/build_store.py` (the inputs of 24 weekly decisions, with a closed list of what may be
  stored); the package `app/spmm_app/engine/`; the value objects of the lab in `ports.py` (a request outside the
  ranges of memo 20 cannot be written down, so a cost multiplier of zero does not exist); `services/replay.py` and the
  block "The study's decisions, solved again" on the About page.
- **Acceptance list of M4, as run:**
  - Replay: 24 dates × 7 methods with the study's own incoming book: difference 0 for six methods and
    8 × 10⁻¹⁴ for SP-MS. From cash, against the study's `Engine`: 0 for all seven.
  - Glue: limits, costs, covariance, forecast, scenarios and tree inputs equal the study's at $10M, $100M and $1B, and
    with other costs, limits and trade caps (largest difference 9 × 10⁻¹⁹).
  - The store: 2.29 MB (budget 3 MB), nothing later than 2019-12-31, no price, return or volume series; the list of
    its arrays is closed, and six planted leaks are each reported.
  - In the browser, one stored week per method gives the study's book: largest difference 9 × 10⁻¹⁶, 5.3 s for all seven (CC 3.1 s).
- **On a machine with the data** the same adapter offers the 365 decisions of validation through the study's engine; both sources give the
  same books. A panel that goes beyond 2019 stops it, and solving changes no file of the study (tested).
- **Every control does something.** Sixteen controls, each shown to change the book on a stored week.
- **Fault found and fixed.** After a change of schema the build said "nothing changed": it compared the new bundle with
  itself. It now says that the previous one could not be read.
- **On GitHub.** The first run (`397ce0f`, 52665267918) failed in the tests of the app; the commit `6448568` makes a
  failing test name itself in a public note, and run 52666047764 named one: the books of CC with the study's own incoming
  book. Every other test passed there. The cause is the gap that the integer search accepts (P24), not the store: the test
  now says what the solver promises. The first version of this repair (`2de4a39`, run 52667770565) used the relative gap
  only and failed on 2018-01-03 by a hair; HiGHS also has an absolute gap of 0.01 bp, which decides here. In the saved runs
  the gap left is at most 0.00999 bp in the 721 weeks of CC, and it is above the relative gap in 130 of them. This changes no number of the study.
- **To remember for M5 and M6.** From cash, SP-CVaR holds nothing on all 24 dates and SP-MS on 21: starting costs outweigh the forecast
  at λ = 0.05. The cards and the lab should start from the study's own book, or say this.

### 2026-12-29 (late night) — demo app, milestone M5: section 1, the study explained

- **Written.** The layer `content/` (seven cards, the shared formulas, the parameters), the services that fill the texts
  with numbers and references (`cards.py`, `quoted.py`, `references.py`, `words.py`), those behind the teaching figures
  (`lessons.py`, `decisions.py`), `charts/lessons.py`, and the package `views/study/` with the pages Overview, Problem, Data and
  universe, Signals and forecast, Limits and costs, Scenarios, Methods, Solving the tree, Backtest and settings,
  Measures, Workflow, Real-world use; the references of the report are listed on the page About.
- **Acceptance list of M5, as run:**
  - Twelve parts for each of the seven methods, none empty, no mark left open.
  - Every citation key exists; the parameters and the lists of candidates equal `config.yaml`, the settings
    `selected.json`, the numbers of part 10 the two tables of the report.
  - Formulas against `reports/main.tex`, objective and constraints, compared by a test that ignores the layout only. All 15
    labels of the report: [x] vol, [x] ic, [x] alpha, [x] fhs, [x] kernel, [x] V, [x] today, [x] b1, [x] b2, [x] b3, [x] cc, [x] ts (SP
    without the CVaR, SP-CVaR with it), [x] ms, [x] ph, [x] phstop.
  - The hand case of the CVaR: 4 and 10 at 80%, 3 and 7 at 60%.
  - The size of each model is counted on the model that is built from the store (for SP-CVaR 14,745 × 8,714; the tree 10,997 × 5,092).
  - Every link to the code opens a file that defines the function or class named; the scripts and commands of the page
    Workflow exist.
  - Screenshots looked at: every page, light and dark, 1280 and 390 pixels.
- **Sentences that the data did not support, found by the tests and corrected.** "The rules worked before 2013" (four of five
  before costs, three after them); SP-MS depends on the random draw "more than any method but SP-CVaR" (more than any); B3 holds
  "more instruments than the linear programs" (than B2 and SP); the tree that "holds only cash" (never on the 24 dates
  shown, often in the test years); the sample of the figure holds "a few more" broken limits than the model accepts (up to 9 of 100).
- **The browser test** has a fourth visitor: the eleven new pages opened from the menu, their figures drawn, nothing
  wider than a phone, and a link that opens the card of a method on a given week.
- **GitHub.** Run 52668706698 of the commit `f3c03e3` (the last repair of M4) passed; the publishing job waits for the Pages switch.

### 2026-12-29 (late night) — demo app, milestone M6: decision lab and saved variants

- **Written.** `engine/judge.py` (a solved book in every scenario; the value of information), `services/lab.py`,
  `services/variants.py`, `charts/lab.py`, `content/lab.py`, and the pages Decision lab and Saved variants. Decisions P28 to P31.
- **Acceptance list of M6, as run:**
  - With the frozen settings the lab shows the stored book, and says so; each of the sixteen controls changes the request of
    a method that reads it, and only of such a method; the cost multiplier starts at 0.5.
  - In the browser the seven methods solve a calm week (2014-01-08, CC with Form A; 28.8 s from the click to the last book on
    a laptop busy with the other tests) and a stress week (2015-08-26, CC with Form B, 5.1 s), and give the books of the study.
  - The 18 saved variants equal `e2c/summary.csv`, `grids/b3.csv` and `grids/cc.csv`; the rule of the study, applied again,
    picks the frozen settings.
- **The judging was checked against the study:** the losses of the stored books on 24 dates for B1, B2, B3, SP and SP-CVaR
  (no difference), VSS and EVPI on the 72 cases of experiment E2d and the 24 dates of E2b (no difference).
- **Faults found by the tests and repaired.**
  - The message before a second slow solve never appeared: calls of the first timer, still in the queue, ended the second
    wait before the browser had painted. Each wait now has a name of its own (`frame.after_the_paint`).
  - An example lost its view when an answer was already on the page; the note "this week starts from cash" left with the redraw.
  - Three sentences said more than the numbers: with triple costs "every method trades less" (not B2 on 2015-08-26, which
    starts above a limit); an example compared SP and SP-CVaR from two different starting books; "each with one setting changed".
- **GitHub.** Run 52673348374 of the commit `ff97703` (M5) passed.

### 2026-12-30 (night) — demo app, milestone M7: backtest lab

- **Written.** `engine/weekly.py` (the study's loop, one week per call), `engine/failures.py`, `services/job.py` (the job:
  pause, resume, cancel), `services/session.py` (the ledger of the session), `services/backtests.py`,
  `content/backtest_lab.py`, `views/lab/controls.py` (the controls that the two labs share) and the page Backtest lab.
  Decisions P32 to P36.
- **Acceptance list of M7, as run:**
  - Seven methods from two start dates, week by week, equal one call of `backtest.run` exactly; the job gives the same
    result for five sizes of its pieces. The whole period equals the saved runs to 0.01 dollar for B1, B2, B3, SP and
    SP-CVaR, and the first 52 weeks for CC and SP-MS.
  - Pause and resume give the same wealth, to the last digit; a week that fails (a solver without an answer) leaves the
    weeks before it, is told in words and is written in the ledger; a cancelled run keeps its lines.
  - `RESEARCH_LOG.md`, `selected.json` and every file of `results/` and `data/` are unchanged after a session. A date outside
    2013 to 2019 cannot be asked for, and a panel that goes on after 2019 is cut before anything reads it.
  - A window of 52 weeks or less is marked "Mechanics only" and shows no ratio.
- **A whole answer checked against the study:** SP-CVaR with λ = 0.02, one of the saved variants, run through the page's own
  code: return, Sharpe ratio, largest fall and turnover equal the saved ones to 9 digits.
- **In the browser** (Chrome, the built site, `panel.parquet` given by hand): 52 weekly decisions paused, resumed and
  finished in about 10 s, equal to the saved runs; a long job cancelled; no request sends anything.
- **Runs with new settings made while building.** None over the full period. The tests use nine weeks. To time the browser,
  SP was run once with n = 250 on the 52 weeks of 2015; only its time was read. λ = 0.02 is a run of the study.
- **Faults found and repaired:** short windows were annualised (P34); a verdict was printed twice; "luck is not excluded" was
  said of a negative ratio; the time left did not count the redraws of the page (it said 35 s for 80 s), and its first
  correction refused one of the page's own examples in a browser (P36).
- **GitHub.** Run 52681133339 of the commit `3489c7c` (M6) passed.

### 2026-12-30 (morning) — demo app, milestone M8: review

- **The drill.** Four faults were planted in a copy with invented prices after 2019, so that the test years stayed closed.

  | Planted fault | Tests that fail | Reviewers |
  |---|---|---|
  | Scenario draws of the store taken one week later | 20 | all three |
  | Costs multiplied by zero in the weekly loop | 6 | all three |
  | No ledger line after Cancel | 1 | all three |
  | History open until June 2020 | 5 | all three |

  It was not blind: the memo of the lab lists these faults and the reviewers had it. The tests did not depend on that.
- **The review.** Three desks (statistics, buyside-quant, system-design), reading only; each finding was then checked
  on the running app. No wrong number was found on the pages of saved results or in the two labs.
- **Blocking, repaired first:** the weekly books did not respect the data policy (P37). New file, new check of the build,
  past commits rewritten and pushed again with the author's agreement. The commit that the report names keeps its number.
- **Ten findings, all repaired with a test:** the session of the backtest lab (P38, two findings); luck in a short window
  (P39); the detectable ratio (P40); a visitor's file with a missing part is refused in words; a weekly return that differs from
  the saved run by more than 0.2% is an error, and a week without a counterpart is never overlooked; CC is excused in the
  decision lab only when its book costs the model the same within 0.01 bp; the practical page gives both periods, and
  the rate at which CC's promise was broken (3.0% of the weeks in validation, 1.4% in the test, for a promise of 1%); what is weak in
  the data is told on the pages Data, Limits and Scoreboard; one sentence on impact costs corrected; the frozen settings
  are compared with those of the results before anything is solved.
- **Notes, repaired too:** a download of the lab says that it is an exploration, with its week and settings; Student's
  law for the means over 11 stress weeks (2.2 in place of 1.96); a fault in a slow check can be tried again; the shared
  store of configurations is replaced, never changed; the "stress" week of 30 September 2015, with a VIX of 24.5, is named;
  the site build tells of a change in any file it is made from (P41 for the server).
- **Checks after the repairs:** 974 tests of the app, 116 tests of the study, code version unchanged, the whole browser test
  in Chrome; five pages looked at in the app started with the command of `README.md`.
- **Accepted, no change:** the 16 settings of the trees stay outside the 47 trials (told on the page Backtest and
  settings; counted, luck would reach 0.55 in place of 0.52). The browser test on GitHub runs no backtest, because
  the data are not there: it runs on the author's machine before each push.
- **GitHub.** Runs 52689069285 (M7) and 52740499143 (`ab2e3ec`, after the past commits were rewritten) passed.
  Run 52745767187 (`0b167c9`, the repairs) failed: see M9.

### 2026-12-30 (morning) — demo app, milestone M9: release

- **A failed run on GitHub.** In run 52745767187 one check of the browser test failed: the page Workflow, at the width of a
  phone. That page had not changed, and it passed in the two runs before. The check looked once, 0.4 s after the change of
  width. It now looks for up to 5 s, and what is still cut then is a failure. The fault could not be produced here, so
  this cause is likely, not proven. Run 52758908311 (`69b3998`, this milestone) passed, this check included.
- **Two more browsers.** The browser test passes in Chrome (66 of 66), in WebKit, the engine of Safari (66 of 66), and in
  Firefox (66 of 66, three times in a row). The app needed no change; the test did. It waits until the expected charts are
  there. In WebKit it presses buttons without the mouse of the test program.
- **What the test ignores.** Before the last version of the test, Firefox failed now and then with errors in its console.
  Each kind was traced before it was excused: a module or a font whose loading was cut, and Python stopped in the
  middle of its work. All appear when a page is left: in a trial with 147 changes of page the third appeared 21
  times, always within 0.02 s of the change. The test ignores these four texts within one second of a change of page, and
  nothing else.
- **A fresh copy.** `check.sh` was run in a new clone without the downloaded data, on `0b167c9` with the changes of M9 made
  by then (before the last sentence of the page About and the last changes of the test). It passed: 899 tests of
  the app, 75 skipped for want of the data; 92 tests of the study, 24 skipped; 62 checks in Chrome, no backtest.
- **Time until the first page is shown**, one tab, this laptop, stand-in server, two trials (seconds):

  | Browser | First visit | Later visits |
  |---|---|---|
  | Chrome | 17.5 | 11.8 and 12.9 |
  | Firefox | 18.5 | 7.5 and 7.5 |
  | WebKit | 18.7 | 12.9 and 12.9 |

- **Not tried:** a real phone (the pages are tested at the width of one, 390 pixels; the page About says so), and the public
  address, which answers 404 until Pages is on.
- **Checks on the final files:** `bash app/tools/check.sh` passed: 974 tests of the app, 116 tests of the study, code version
  unchanged, 66 checks in Chrome.

### 2026-12-30 (afternoon and evening) — demo app: the public address, and milestone M10: a Chinese version

- **The public address.** The author switched Pages on. The browser test on
  `https://weyoweyo.github.io/IFT6512-Projet-Final/` (commit `6d778f0`): 66 of 66 checks in Chrome, Firefox and WebKit.
- **What was asked** (the author, 2026-12-30): a switch between Chinese and English; English allowed for professional
  terms; the Chinese "easy and concise and very natural".
- **What was built.** A switch at the top right of every page, `?lang=zh` in the address, and the Chinese of every text:
  about 1,780 entries in `content/zh/`, for the 24 pages, the figures, the tables, the messages and the loading screen. The
  translation was written by the assistant; **the author has not yet read it.**
- **How the English was protected.** A tour of 181 views was saved before the change and after it. The English is the
  same everywhere, except for the measured times and one repair (the table of the experiments said "Chooses –" where
  nothing is chosen).
- **How the Chinese was checked.** Every entry keeps the numbers, formulas, references and links of its text. 187 views are
  opened in Chinese, those that only the public site shows included: no English sentence is left, no error. On the 24
  pages both languages print the same decimal numbers, and the files to download are the same on the pages and in the
  decision lab. The pages were then looked at on screenshots.
- **Faults found on the way, all repaired:** words of the Chinese in two downloaded files; axis titles with words that did not
  belong there; two titles that were cut; three lines of the page About that only the public site shows; the choice lost
  from the address in WebKit (P44).
- **A failed check, not caused by the app.** One test of the weekly stepper failed in the first full run: the solver of CC had
  reached its time limit on a machine that was too busy (P45). The next two runs passed.
- **Checks on the final files:** `bash app/tools/check.sh` passed: 4,897 tests of the app (3,866 of them on the two languages, most
  of them one entry each), 116 tests of the study, code version unchanged, 78 checks in Chrome. The same 78 checks pass in
  Firefox and in WebKit.
- **Not done:** the messages that Streamlit itself writes (the box to choose a file) stay in English.
- **The first run on GitHub (commit `c855ed5`) failed, so nothing was published.** One check of the browser test failed out of
  78: the lab's message before the slow method did not come within 90 s. The seven methods were solved (150 s, against 31 s
  on the laptop) and gave the books of the study. The same check failed in the same way on the four slow cores of
  the laptop, where only this second message was late. Repaired in the test, not in the app (P46). The repaired test passes 78 of
  78 in Chrome, Firefox and WebKit on the laptop.
- **The second run on GitHub (commit `39a3cad`) passed and published the site**: 10 min 38 s for the tests of the app, 5 min 50 s for
  the browser test. The public address serves this commit and passes 78 of 78 checks in Chrome, Firefox and WebKit; the
  first page opens after 20.7, 22.9 and 20.1 s.
- **The plan** `docs/plan-app.md` has a section M10, written after the work was built.

## 6. Verification record

| What | How | Result |
|---|---|---|
| Golden values in every spec test plan | `probes/golden.py`; then as pytest cases against the package | All match |
| Shrinkage estimator | Own formula against scikit-learn (spec 02 test) | Equal to 1e-10 |
| Calendar counts | Tests on the frozen panel | 365 validation decisions, 364 weeks |
| 24 dates | Test against the spec 15 table | Identical |
| Chance constraint toy (spec 11) | Form A x = 1.9608 / 3.1311 / 4.0; Form B 1.9608 / 2.5465 | Match |
| Two-stage toy (spec 12) | RP −0.0092847, EEV −0.0075215, WS −0.0875750, VSS 0.0017632, EVPI 0.0782903; CVaR and static variants | Match |
| Multistage toy (spec 13) | λ = 0 / 0.2 / 0.6: w = 2 / 2 / 0, objective −0.05 / −0.03 / 0; node form = scenario form with NA rows; SDDP lower = upper | Match |
| Farmer problem | Extensive form −108,390 at (170, 80, 250); WS −115,406; EEV −107,240; PH fixed and adaptive Converged within 0.1%; SDDP lower = upper = −108,390 | Match |
| Real trees | 585 nodes, 512 paths, Σp = 1, set means = μ to 1e-12; SDDP bounds monotone and bracketing the extensive form | Pass |
| PH on real trees | Full E3a (2026-12-29): converges on the two 2018 dates for ρ ≥ ρ_ref and on 2015-08-26 with the fixed 10ρ_ref; Wrong (22–57 bp), Limit or Infeasible elsewhere and on the large trees; SDDP converges everywhere. At λ_ms = 0 (script 22) no run is Wrong | Reported as found (§5, report Section 5.6) |
| Full validation run | Logs scanned for errors; every selection traced to its table; S jumps, VSS ≈ 0, B1 volatility and breach counts explained from the code and specs; Figures 3 and 5 inspected | No bug found; two degenerate experiments (§2 item 5) |
| Backtest | Reconciliation < 1e-6 $; ZERO grows at the bill rate; determinism; doubling costs never helps; no look-ahead for all seven methods on five random weeks with the data cut at t_j | Pass |
| Vault, ledger, freeze | Tests in a temporary folder | Pass |
| Notebook | Executed headless in the three modes (last time 2026-12-29, evening) | Quick: 4.0 min, no error. Report: 0.3 min, 374 of the 375 quoted numbers (the other is a computing time) and the 14 tables equal to the submitted ones, PDF built. Full: the run of `runs/2026-12-29_11-30-56/`, continued in a copy with the two added checks (31 min): 373 of the 375 quoted numbers reproduced, none different, one a computing time, one not computed (239 of 240 trees, README Section 8); the 14 tables (1,225 numbers) and the raw files of the two checks equal; PDF built; the test period was not run again |
| Test run | Rerun after the I22 fix compared with the first attempt | Six methods identical to the cent (SP-MS is the only one that changed: it had crashed) |
| Code version after the report work | `code_version()` | 8f17b30aafa2 = frozen version; 115 tests pass; ruff clean |
| Report numbers | Every table body generated from `results/tables/*.csv`; the numbers quoted in the text recomputed by `scripts/93_report_numbers.py`; a reviewer compared every number and claim with the result files | Several claims corrected (§5) |
| Report formulas | A reviewer compared sections 2 to 4 with the code, equation by equation | Notation completed; no formula of the code found wrong |
| Difference of two Sharpe ratios | Leave-one-out estimate (in the tests) and block bootstrap on the test weeks | Same p-values up to 0.02 |
| Random draws | Script 23, five draws | B2, SP, CC stable; SP-CVaR and SP-MS not (§5) |
| References | Every entry with a DOI compared with its Crossref record (2026-12-29) | Goulart and Chen completed (volume, number, pages); the others agree. Reading the works cited is the author's part |
| Values from memory (`memory.md` §7) | The moves of the Bank of Japan after January 2025 were checked at the source (`data/NOTES.md`); the others not | **To do by the author** |
| Second check: numbers | A reviewer computed the 375 quoted numbers and the 506 cells of the tables again from the raw results | All agree |
| Second check: backtests | The accounts of the seven saved validation backtests replayed from the saved books, with separately written code for the volatility, the volume, the costs, the NAV and the measures | NAV within $0.000001; measures equal |
| Second check: PH against the paper | `models/ph.py` read beside the pages of Zehtabian and Bastin (2016): constants, ρ₀, stopping test, the three steps of the rule | Two tests of the rule differ (I27). Script 24 with the paper's tests: six wrong stops remain at λ_ms = 0.05 (23–58 bp); 11 of 12 runs converge at λ_ms = 0 |
| Second check: loop of script 24 | Test on a 64-path tree: the copied loop with the package's tests against `ProgressiveHedging.run` | Same status, iterations and history |
| Second check: table comparison of the notebook | `compare_tables` tried on copies of the tables with one changed cell (a change of 0.0003 in Table 10; an infinite value replaced by 2520) | Both reported as different; the three saved runs still equal |
| Second check: references | The 41 entries with a DOI compared again with Crossref; the chapters cited of Birge and Louveaux with its table of contents | All agree; the 44 entries are all cited |
| Second check: state of the project | `code_version()`; all tests; ruff; tables and quoted numbers built again | 8f17b30aafa2; 116 pass; clean; tables identical, 397 numbers of which the 375 earlier ones unchanged |
| Second check: notebook | Executed headless in the three modes after the changes | Quick: 4.3 min, no error. Report: 0.3 min, 396 of the 397 quoted numbers (the other is a computing time) and the 14 tables equal to the submitted ones, PDF built. Full: the copy continued with the new check (4.9 min), its file equal to the submitted one, 395 of 397 numbers reproduced, none different, one a computing time, one not computed (239 of 240 trees) |
| Demo app M0: frozen code in the app | `engine.capabilities()` on the laptop and in the browser; `build_site.frozen_code_version` against `spmm.experiments.common.code_version` and `selected.json`; the unpacked archive run alone in a new process | 8f17b30aafa2 in every case; LP −1, QP 0.25 at (0.5, 0.5) |
| Demo app M0: the rule checker | 34 planted faults (a thread, a sleep, a file write, a wrong import between layers, an identifier, a path of a machine) | All caught; 16 correct pieces of code or text pass |
| Demo app M0: guards of the site build | Copies of the shipped tree with one line added to `src/spmm/costs.py`, one byte added to a wheel, another Streamlit version; a budget of 1 kB; a folder that is not a build | Each build refused with its named error; the foreign folder left untouched |
| Demo app M0: the site in a browser | `node app/tools/e2e.mjs` on the built site behind a stand-in for GitHub Pages | 22 checks pass (§5) |
| Demo app M1: bundle against the report | `build_bundle.check` on the committed bundle: accounts, Table 8, the selection tables, the attribution, the paired tests and cash returns of `text_numbers.csv` | No difference above 10⁻⁸ (relative) |
| Demo app M1: the checks themselves | 13 single changes and one planted e-mail address in copies of the bundle; six damaged manifests or files; six damaged bundles given to the site build | Each caught with its own message |
| Demo app M1: standard error of one Sharpe ratio | Against `sharpe_difference_test(e, −e)` on 16 random series; the hand case of four weeks; coverage of the 95% interval on 1,000 samples | Equal to 10⁻⁹; 2.79 and 4.32; between 92% and 97% |
| Demo app M1: can market history be rebuilt? | Rank of the weekly books against the published gains, per week and class | See P11: yes with weekly gains by class (not published); 0.08% and 0.01% of the instrument-weeks with what is published |
| Demo app M2: figures against the study | `test_app_results.py`: last value of $1, drawdown, cash return, cost parts, bridge, calm and stress means, VaR and CVaR, weeks above a limit and VaR exceedances against the saved measures and `spmm.metrics` | Equal to 10⁻⁸ or better; the bridge to 1.5 bp per year (the first trade is paid before the first NAV) |
| Demo app M2: the pages in a browser | `node app/tools/e2e.mjs` on the built site: controls in the address and kept between pages, every chart drawn, a download, dark mode, a shared link | 31 checks pass |
| Demo app M4: replay | `test_app_store.py`, `test_app_store_cc.py`: 24 dates × 7 methods × 2 starting books from the store; `test_app_history.py`: the stored inputs against `WeekContext`, field by field, at three fund sizes | Differences 0 to 8 × 10⁻¹⁴; inputs equal up to rounding |
| Demo app M4: what the store gives away | Rank of the known numbers (books, NAV, sleeve portfolios and returns) per stored week; coverage of the days by the scenario draws | 1 of 720 instrument-weeks fixed; 85% of the days dated if the draw days were stored, so they are not (P20) |
| Demo app M3: sentences against the report | `test_app_experiments.py`: the report's sentences on the chance constraint, the sample size, the value of scenarios, risk aversion, stages, trees, algorithms, paired tests and draws, rebuilt from the bundle and looked up in `reports/main.tex` | All found |
| Demo app M3: the pages in a browser | `node app/tools/e2e.mjs` on the built site: the eight pages, one experiment opened by a link and another by its control | 37 checks pass |
| Demo app M5: texts against the study | `test_app_formulas.py`, `test_app_cards.py`, `test_app_lessons.py`: formulas and constraints against `reports/main.tex`; settings against `config.yaml` and `selected.json`; numbers against Table 8; model sizes counted; links to the code; the claims of the texts computed again | All agree, after five sentences were corrected (§5) |
| Demo app M5: the pages in a browser | `node app/tools/e2e.mjs` on the built site: the eleven new pages, their figures, tables and formulas at the width of a phone, a link to one card on one week | 50 checks pass |
| Demo app M6: judging against the study | `test_app_lab.py`: losses and objective terms of the stored books; VSS and EVPI against the files of E2b and E2d; the settings that each method reads, tried one by one; the variants against the saved tables | Differences 0 (SP-MS terms 4 × 10⁻¹³) |
| Demo app M6: the lab in a browser | `node app/tools/e2e.mjs` on the built site: seven methods on two weeks, six views, an example, the four families of variants, the message before a slow solve | 60 checks pass, after two faults of the page were repaired (§5) |
| Demo app M7: the weekly stepper against the study's loop | `test_app_weekly.py`: seven methods from two dates, step by step against one call; the whole period against the saved runs | Same numbers; 0.01 dollar on $100M at most |
| Demo app M7: the page | `test_app_backtests.py`: job, ledger, plan, a saved variant found again through the page's code, a failing week, a cancelled run, the study's files before and after | All pass |
| Demo app M8: the review | Four planted faults; ten findings checked on the running app, repaired, each with a test; reconstruction of market returns from the published books tried by the build | All faults caught; 974 tests; 0.0% of the returns found |
| Demo app M9: three browsers | `node app/tools/e2e.mjs --browser chrome`, `firefox`, `webkit` on the built site | 66 checks pass in each |
| Demo app M9: a fresh copy | `bash app/tools/check.sh` in a new clone without the data | Passes; 75 tests of the app and 24 of the study are skipped (§5) |
| Demo app M7: a backtest in a browser | `node app/tools/e2e.mjs` on the built site, with the prepared data given as a visitor would | 66 checks pass in all |
| Demo app: the public address | `node app/tools/e2e.mjs --base https://weyoweyo.github.io/IFT6512-Projet-Final/` in Chrome, Firefox and WebKit, commit `6d778f0` | 66 checks pass in each |
| Demo app M10: the two languages | `test_app_language.py`, `test_app_language_views.py`, `test_app_language_same.py`; English views saved before and after; `node app/tools/e2e.mjs` in the three browsers | 3,866 tests; English unchanged in 178 of 181 views, the three others explained (§5); 78 checks pass in each browser, on the laptop and at the public address (commit `39a3cad`) |

## 7. AI-use log (source for the declaration)

| Date | Tool and version | Task | Parts concerned | How the output was checked |
|---|---|---|---|---|
| Nov 2026 | As declared in the interim report | Interim report | Interim report | As declared there |
| 2026-12-28 | Claude Code 2.1.331 in Visual Studio Code, model claude-fable-5-2 | Read the interim report, course notes and finance notes; refined the five strategy rules | Specs 03–08 | Prototype run on data to 2019; quotations located in the notes |
| 2026-12-28 | same | Wrote and ran data-checking scripts | `docs/specs/probes/` | Numbers printed by the scripts; two cross-checks against an independent library |
| 2026-12-28 | same | Drafted the specifications | Specs 01–17 | Golden cases recomputed by script; a second agent reviewed the memos |
| 2026-12-28 | same | Wrote `memory.md` and `progress.md` | Project records | Read by the author |
| 2026-12-28 | Claude Code in Visual Studio Code (extension 2.1.337, CLI 2.1.331), model claude-opus-5-5 | Wrote the whole first version of the code: package, scripts, notebook, tests, README, `CODE_STRUCTURE.md`, data notes; resolved the ambiguities of the specs (§4) | `src/`, `scripts/`, `tests/`, `notebooks/`, `README.md`, `CODE_STRUCTURE.md`, `data/NOTES.md` | 114 tests including every golden case of the specs; the farmer problem against the textbook values; no-look-ahead and reconciliation checks; a second agent audited the specs; **the author has not yet reviewed the code** |
| 2026-12-29 | same | Ran the full validation (every step but the freeze), at the author's request; checked and summarized the results | `results/`, this file | Logs, tables and figures read; anomalies traced to the code and specs (§5) |
| 2026-12-29 | same | Reran E3c at λ_ms = 0, froze the settings, ran the test period (fixed bug I22 and re-froze), wrote the report draft and scripts 91–92 | `src/spmm/methods.py`, `experiments/e3.py`, `tests/`, `scripts/91–92`, `reports/` | Regression test; rerun identical for six methods; every report number traced to a result file; pages rendered and inspected; **the report was read by the author** (the author's statement, 2026-12-29) |
| 2026-12-29 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6 | Added the repository link; expanded section 2.2 of the report (calculation of α, worked example, one reference); added section 4.1 on B1, B2 and B3; explained every experiment (E0–E5) and its place in the report in `CODE_STRUCTURE.md` | `reports/main.tex`, `reports/references.bib`, `CODE_STRUCTURE.md`, this file | Formulas compared with specs 02–08 and the code; raw IC of the example recomputed separately from the scores and returns; pages rendered and inspected; **the new sections of the report were read by the author** (the author's statement, 2026-12-29) |
| 2026-12-29 | same | Rewrote the notebook, wrote `scripts/run_folder.py` and `scripts/report_view.py`, gave scripts 91 and 92 input and output folders | `notebooks/`, `scripts/`, `README.md`, `CODE_STRUCTURE.md`, `memory.md`, this file | Quick mode runs without error; full mode with the replayed test period run once (`runs/2026-12-29_11-30-56/`, 91 min): 30 of 30 code cells without error, all 10 settings and all 14 tables equal to the submitted ones, 5 figures identical; checksums of the 488 files of `results/`, `reports/`, `data/` and `RESEARCH_LOG.md` unchanged; **the author has not yet read the new notebook** |
| 2026-12-29 | same, with six review agents (same model) | Final check of all the files; corrected the report, `README.md`, `CODE_STRUCTURE.md` and the notes; wrote scripts 22, 23 and 93 and ran the two added checks (§5) | `reports/`, `README.md`, `CODE_STRUCTURE.md`, `data/NOTES.md`, `scripts/`, `notebooks/`, `memory.md`, this file | Each finding checked again against the code or the result files; notebook run in its three modes; 115 tests; code version and submitted results unchanged; pages of the PDF inspected; **the new version of the report was read by the author** (the author's statement, 2026-12-29); the scripts and the other documents not yet |
| 2026-12-29 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-fable-5-2, with five review agents (same model) | Second final check of all the files, also of the code written at the first check; corrected the report, the scripts outside the package, two tests, the notebook and the documentation; wrote `scripts/24_ph_published_rule.py` and ran it (I27) | `reports/`, `scripts/`, `tests/`, `notebooks/`, `README.md`, `CODE_STRUCTURE.md`, `data/NOTES.md`, `memory.md`, this file | Each finding checked again against the code, the result files or the paper; quoted numbers and tables computed again; backtest accounts replayed with separate code; 116 tests; notebook run in its three modes; code version and submitted results unchanged; pages of the PDF rendered and read; **the report as pushed (commit 93f1b97) was read by the author** (the author's statement, 2026-12-29); the changes of the scripts, the tests, the notebook and the other documents not yet reviewed |
| 2026-12-29 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-fable-5-2, with three consulting agents (system-design, buyside-quant, statistics; same model) | Feasibility probes and specifications of a demo app (Streamlit in the browser, GitHub Pages); not part of the graded report | `docs/specs/18`–`21`, `docs/specs/README.md`, `docs/specs/probes/app/`, this file | Every run time and identity measured by a probe script; hand cases of the memos recomputed; claims of the agents about the code checked in the package; numbers quoted by the agents not copied. **Not yet read by the author** |

| 2026-12-29 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-fable-5-2 | Demo app, milestone M0: architecture note and plan; the app skeleton, the site builder, the stand-in server, the browser test, the tests and the publishing workflow; not part of the graded report | `app/`, `.github/workflows/app.yml`, `.gitignore`, `docs/architecture-app.md`, `docs/plan-app.md`, `memory.md`, this file | `bash app/tools/check.sh`: 122 tests of the app, 116 tests of the study, code version unchanged, site built twice with the same bytes, 22 checks in headless Chrome; screenshots looked at. **Not yet read by the author** |
| 2026-12-29 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6 (`services/statistics.py` begun with claude-fable-5-2) | Demo app, milestone M1: the results bundle, its builder, its reader and its tests; not part of the graded report | `app/`, `memory.md`, this file | `bash app/tools/check.sh`: 192 tests of the app, 116 tests of the study, code version unchanged; the bundle compared with the tables and quoted numbers of the report; planted faults caught; 24 checks in headless Chrome. **Not yet read by the author** |
| 2026-12-29 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6 | Demo app, milestone M2: the charts, the first four results pages and their tests; not part of the graded report | `app/`, `README.md` (§13), `memory.md`, this file | `bash app/tools/check.sh`: 282 tests of the app, 116 tests of the study, code version unchanged, 31 checks in headless Chrome; screenshots looked at one by one. **Not yet read by the author** |
| 2026-12-29 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6 | Demo app, milestone M3: the pages on books, stochastic programming, algorithms and reliability, and their tests; not part of the graded report | `app/`, `README.md` (§13), `memory.md`, this file | `bash app/tools/check.sh`: 367 tests of the app, 116 tests of the study, code version unchanged, 37 checks in headless Chrome; the sentences of the pages looked up in the report; screenshots looked at. **Not yet read by the author** |
| 2026-12-29 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6 | Demo app, milestone M4: the decision store and its builder, the engine adapter, the self-check of the About page, and their tests; not part of the graded report | `app/`, `memory.md`, this file | `bash app/tools/check.sh`: 458 tests of the app, 116 tests of the study, code version unchanged, 38 checks in headless Chrome; the study's saved books found again from the store, on the laptop and in the browser. **Not yet read by the author** |
| 2026-12-29 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6 | Demo app, milestone M5: the thirteen pages that explain the study, the seven method cards, the teaching figures and their tests; not part of the graded report | `app/`, `README.md` (§13), `memory.md`, this file | `bash app/tools/check.sh`: 752 tests of the app, 116 tests of the study, code version unchanged, 50 checks in headless Chrome; formulas, settings and numbers compared with the report by tests; screenshots looked at. **Not yet read by the author** |
| 2026-12-29 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6 | Demo app, milestone M6: the decision lab, the saved variants and their tests; not part of the graded report | `app/`, `README.md` (§13), `memory.md`, this file | `bash app/tools/check.sh`: 852 tests of the app, 116 tests of the study, code version unchanged, 60 checks in headless Chrome; judged losses, VSS and EVPI compared with the saved experiments; screenshots looked at. **Not yet read by the author** |
| 2026-12-30 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6 | Demo app, milestone M7: the backtest lab and its tests; not part of the graded report | `app/`, `README.md` (§13), `memory.md`, this file | `bash app/tools/check.sh`: 937 tests of the app, 116 tests of the study, code version unchanged, 66 checks in headless Chrome; the stepper compared with one call of the study's loop and with the saved runs; screenshots looked at. **Not yet read by the author** |
| 2026-12-30 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6, with three review agents (statistics, buyside-quant, system-design; same model) | Demo app, milestone M8: review with planted faults, the repairs and their tests; past commits of the app rewritten with the author's agreement; not part of the graded report | `app/`, `README.md` (§13), `CODE_STRUCTURE.md` (§12), `memory.md`, this file | Each finding checked on the running app before its repair; `bash app/tools/check.sh`: 974 tests of the app, 116 tests of the study, code version unchanged, the browser test in Chrome. **Not yet read by the author** |
| 2026-12-30 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6 | Demo app, milestone M9: the browser test made to work in three browsers, one sentence of the page About, the documents; not part of the graded report | `app/tools/`, `app/spmm_app/views/about.py`, `README.md` (§13), `CODE_STRUCTURE.md` (§12), `memory.md`, this file | `bash app/tools/check.sh`: 974 tests of the app, 116 tests of the study, code version unchanged, 66 checks in Chrome; the same 66 checks in Firefox and WebKit; an earlier state of the milestone checked in a fresh clone (§5). **Not yet read by the author** |
| 2026-12-30 | Claude Code in Visual Studio Code (extension 2.1.358), model claude-opus-5-6 | Demo app, milestone M10: the switch between English and Chinese, the Chinese of every text, their tests; not part of the graded report | `app/`, `.github/workflows/app.yml`, `README.md` (§13), `CODE_STRUCTURE.md` (§12), `memory.md`, this file | `bash app/tools/check.sh`: 4,897 tests of the app, 116 tests of the study, code version unchanged, 78 checks in Chrome, the same in Firefox and WebKit; English views compared before and after; screenshots looked at. **The Chinese not yet read by the author** |

Add one row for each later session: code written, tests it had to pass, and what the author
checked personally.

## 8. Test-period disclosure

See `memory.md` §8. In addition, during the implementation:

- The panel is built from the full raw files (2007–2026) once; every computation then loads it
  truncated at 2019-12-31.
- An early version of `scripts/01_panel.py` printed the daily returns above 25% in absolute
  value for the whole sample, which showed three rows after 2019-12-31 (ticker, date and return).
  The script now shows only rows up to 2019-12-31 and counts the later ones (3). Nothing was
  computed from them and no design choice used them.
- Before the test run, no return of any strategy, sleeve or portfolio after 2019-12-31 had been computed.
  The tests never load the test period.
- Test run: done once, 2026-12-29 (first attempt stopped by a bug, I22; rerun after re-freezing
  with the same settings). The report says so (Section 5.8). Figure 5's stress shading of the
  test weeks was added after the run (report only, I23); nothing was tuned after it.
- After the test run (2026-12-29): one replay of the whole study, approved by the author (§2); the saved test
  results were read to write the report (calendar years, contributions, size of the breaches, tests of the
  Sharpe ratios); one data check loaded the panel of 2020–2026 to measure what the missing Bank of Japan moves
  change in the CARRY scores (scores only: no method was run). The checks of I25 use validation dates only.
- Second final check (2026-12-29, night): the saved test results were read again to verify the numbers of the report;
  the saved test books of 27 December 2023 and the daily returns of the 2- and 5-year futures of that week were read to
  measure the doubtful price of 28 December 2023 (`data/NOTES.md`). No method was run on the test period. The check
  of I27 uses validation dates only.

## 9. Risks

| Risk | What to do |
|---|---|
| The full validation run takes time | 1 h 26 min with 6 processes (2026-12-29); each script can be rerun alone. The notebook writes to its own folder in `runs/`, so it no longer touches `results/`; avoid running it beside a script only because the solve times would be wrong |
| The MILP is slow in a weekly loop | E1 switches the backtest to Form B when the median Form A time on the 24 dates is above 20 s |
| Progressive hedging does not converge on the real trees | Report the status and the gap honestly (Table 8); SDDP and the extensive form agree |
| SP-CVaR or SP-MS hold empty books at the selected λ | Expected from the homogeneity of mean–CVaR (`memory.md` §6); the selection score and D21 handle it; say so in the report |
| Validation results are weak or negative | Expected; reported |
| The report runs over 15 pages | The body ends on page 15, with about 2 free lines (the references now start on page 16): any addition needs a cut elsewhere |
| A reference cannot be verified | Do not cite it |
