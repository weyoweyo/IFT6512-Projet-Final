# progress.md — status, checklist and log

Read `memory.md` first, then this file; `CODE_STRUCTURE.md` maps the code. Update this file at
the end of every work session.

Last updated: 2026-12-28, night.

## 1. Status

| | |
|---|---|
| Phase | **First version implemented.** Specs 01–17 are coded and tested; the whole workflow ran end to end in quick mode |
| Code | Package `spmm` in `src/` (about 7,000 lines), 16 scripts, notebook `notebooks/run_project.ipynb`; 114 tests pass (`uv run pytest`, 31 s); ruff clean |
| Data | Frozen under `data/raw/` (manifest committed, files not in git); panel built |
| Results | Quick-mode results only (`results/quick/`, not in git). **No full validation run yet. Test period not run** |
| Git | First commit on `main`, pushed to `origin` (see `git log`). `docs/` stays ignored |
| Deadline | End of December 2026 |
| Next step | The full validation run: `bash scripts/run_all.sh` (several hours with 4 processes), then read the results before `scripts/30_select.py` and the single test run |

## 2. Waiting on the author

1. **Review the implementation decisions I1–I20 (§4)** and the specs' D1–D21. The author asked
   for an independent first version; every judgement call is listed in §4 so it can be reverted.
2. **Feedback on the interim report.** Not seen by the assistant; the final report must integrate it.
3. **Values taken from memory**, to verify: futures margin ratios (D13), futures multipliers and
   tick sizes, the Bank of Japan rate table, expense ratios of GLD and SLV, the farmer data
   (the code reproduces the book's −108,390, which supports it).
4. **Submission route**: StudiUM archive or GitHub. The raw data is not in git (I17); a StudiUM
   archive should include `data/raw/`.
5. **Launch the full validation run** (hours) and decide when to freeze and run the test period.
6. Is a Gurobi licence available? Only an optional cross-check; not used.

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

### Phase 2 — two-stage and chance-constrained models (code done; full runs to do)

- [x] Two-stage LP; variants MV, static, WS; golden table (12)
- [x] Chance-constrained model, Forms A and B; golden table (11)
- [x] B2 and B3 (14)
- [x] E0, E2a, E1, E2c, E2b, E2d, B3 and CC grids: code, quick runs
- [ ] Full validation runs of these experiments
- [ ] **Gate:** WS ≤ RP ≤ EEV on every week (holds in the quick run); N, λ, λ_mv, ε selected

### Phase 3 — multistage, final run, report

- [x] Tree, extensive form (13)
- [x] Farmer problem: extensive form, progressive hedging, SDDP agree (13)
- [x] E3a, E3c, E3b: code, quick runs
- [x] SP-MS in the backtest
- [x] Tables, figures, README with the script map, notebook, `CODE_STRUCTURE.md`
- [ ] Full runs of E3b, E3a, E3c, E4 validation
- [ ] `results/selected.json` frozen; **the single test run** (E4)
- [ ] Report, 15 pages at most (17); references verified at the source
- [ ] AI declaration written from §7 below
- [ ] Submission checklist of spec 17 item 8

## 4. Implementation decisions (first version, 2026-12-28)

Taken by the assistant on the author's instruction to use its best judgement; each can be
reverted. D21 is a design decision; I1–I20 are implementation choices or resolutions of
ambiguities found by an audit of the specs.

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

Other notes:

- E3b uses a one-day state look-ahead exactly as spec 15 defines it (the sleeve-level simulation
  applies the root decision to the realized week); it is a stand-alone experiment, not part of E4.
- Risk: E2a at λ = 0.05 may be uninformative if most dates have v* = 0 (empty book). In the quick
  run the mean-matched v̂ was 0 at λ = 0.05. Check on the 24 dates in the full run; if so, report
  E2a at λ = 0 as well.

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
| PH on real trees | Adaptive: status Wrong after 290 iterations; fixed ρ ∈ {0.1, 1, 10}·ρ_ref not converged in 200 | Reported as found; known behaviour of PH on such LPs |
| Backtest | Reconciliation < 1e-6 $; ZERO grows at the bill rate; determinism; doubling costs never helps; no look-ahead for all seven methods on five random weeks with the data cut at t_j | Pass |
| Vault, ledger, freeze | Tests in a temporary folder | Pass |
| Notebook | Executed headless in quick mode | 154 s, no error |
| References | Not checked at the source | **To do by the author** |
| Values from memory (`memory.md` §7) | Not checked | **To do** |

## 7. AI-use log (source for the declaration)

| Date | Tool and version | Task | Parts concerned | How the output was checked |
|---|---|---|---|---|
| Nov 2026 | As declared in the interim report | Interim report | Interim report | As declared there |
| 2026-12-28 | Claude Code 2.1.331 in Visual Studio Code, model claude-fable-5-2 | Read the interim report, course notes and finance notes; refined the five strategy rules | Specs 03–08 | Prototype run on data to 2019; quotations located in the notes |
| 2026-12-28 | same | Wrote and ran data-checking scripts | `docs/specs/probes/` | Numbers printed by the scripts; two cross-checks against an independent library |
| 2026-12-28 | same | Drafted the specifications | Specs 01–17 | Golden cases recomputed by script; a second agent reviewed the memos |
| 2026-12-28 | same | Wrote `memory.md` and `progress.md` | Project records | Read by the author |
| 2026-12-28 | Claude Code in Visual Studio Code (extension 2.1.337, CLI 2.1.331), model claude-opus-5-5 | Wrote the whole first version of the code: package, scripts, notebook, tests, README, `CODE_STRUCTURE.md`, data notes; resolved the ambiguities of the specs (§4) | `src/`, `scripts/`, `tests/`, `notebooks/`, `README.md`, `CODE_STRUCTURE.md`, `data/NOTES.md` | 114 tests including every golden case of the specs; the farmer problem against the textbook values; no-look-ahead and reconciliation checks; a second agent audited the specs; **the author has not yet reviewed the code** |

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
- No return of any strategy, sleeve or portfolio after 2019-12-31 has been computed. The tests
  never load the test period.
- Test run: not done.

## 9. Risks

| Risk | What to do |
|---|---|
| The full validation run takes hours | Run `scripts/run_all.sh` with 4 processes overnight; each script can be rerun alone |
| The MILP is slow in a weekly loop | E1 switches the backtest to Form B when the median Form A time on the 24 dates is above 20 s |
| Progressive hedging does not converge on the real trees | Report the status and the gap honestly (Table 7); SDDP and the extensive form agree |
| SP-CVaR or SP-MS hold empty books at the selected λ | Expected from the homogeneity of mean–CVaR (`memory.md` §6); the selection score and D21 handle it; say so in the report |
| Validation results are weak or negative | Expected; report them |
| The report runs over 15 pages | Budget of spec 17; tables before text |
| A reference cannot be verified | Do not cite it |
