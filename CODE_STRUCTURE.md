# CODE_STRUCTURE.md — how the code is organised

Read `memory.md` for the project and the design, `progress.md` for the status. This file maps the
code: the layers, every module and the spec it implements, the main objects, the flow of one
weekly decision, the conventions, and where each result is written.

All code is in the package `spmm` (`src/spmm/`, about 7,000 lines). The scripts in `scripts/` and
the notebook `notebooks/run_project.ipynb` only call package functions; no logic lives in them.

## 1. Layers

Each layer imports only from the layers above it in this list, so lower layers can be tested
without higher ones (the models know nothing of the backtest, the backtest nothing of the
experiments).

| # | Layer | Modules | Specs |
|---|---|---|---|
| 0 | Foundations | `paths`, `config`, `seeds`, `universe` | 16 |
| 1 | Data | `data/download`, `data/panel`, `data/calendar` | 01 |
| 2 | Market state | `risk`, `market` | 02 |
| 3 | Signals | `sleeves/*`, `signals` | 03–08 |
| 4 | Week inputs | `scenarios`, `limits`, `costs` | 09, 10 |
| 5 | Optimization | `models/build`, `models/solve`, `models/common`, `models/chance`, `models/twostage`, `models/meanvar`, `models/tree`, `models/multistage`, `models/ph`, `models/sddp`, `models/farmer` | 11–13 |
| 6 | Methods | `baselines`, `methods` | 14 |
| 7 | Backtest and measures | `backtest`, `metrics` | 14, 15 |
| 8 | Experiments | `experiments/common`, `e0`, `e1`, `e2a`, `e2b`, `e2c`, `grids`, `e3`, `e4` | 15 |
| 9 | Report and entry points | `report/tables`, `report/figures`, `cli`; `scripts/`, `notebooks/` | 16, 17 |

## 2. Modules

### Foundations

| Module | What it does | Main names |
|---|---|---|
| `paths.py` | Every folder of the project (`ROOT`, `RAW`, `PROCESSED`, `RESULTS`, `TABLES`, `FIGURES`), the ledger `RESEARCH_LOG.md` and `results/selected.json` | `ensure` |
| `config.py` | Loads `config.yaml` (every model parameter, with its source) into read-only sections; `override` returns a modified copy (E5) | `Config`, `default_config` |
| `seeds.py` | Seeds from SHA-256 of labels, so a stream never depends on the order of execution or the process | `seed_of`, `rng` |
| `universe.py` | The 30 instruments in fixed order 0–29, their classes, currencies, sleeve universes, ETF and futures masks | `TICKERS`, `IX`, `UNIVERSE`, `IS_ETF` |

### Data (spec 01)

| Module | What it does | Main names |
|---|---|---|
| `data/download.py` | Downloads Yahoo prices, the French monthly bill rate and the Fed GSW curve once; freezes them with a SHA-256 manifest | `download_all`, `verify_manifest` |
| `data/panel.py` | Daily panel on the SPY calendar: excess returns, the futures roll repair (D1), bill rate (D2), quote prices, dollar volume, VIX, carry inputs. Applies the **vault**: without `allow_test` the panel stops at 2019-12-31 | `RawData`, `Panel`, `build_panel`, `load_panel`, `check_vault`, `VaultError`, `big_moves` |
| `data/calendar.py` | Decision days (last Mon–Wed trading day of each ISO week), execution days, period of each decision by its execution day | `Calendar`, `decision_days`, `VALIDATION`, `TEST` |

### Market state (spec 02)

| Module | What it does | Main names |
|---|---|---|
| `risk.py` | EWMA variance (φ = 0.94), floored weekly volatility σ̂, standardized returns and their running sums, Ledoit–Wolf correlation, Σ = D C D, the QLIKE check of φ | `RiskModel`, `ewma_variance`, `ledoit_wolf_correlation` |
| `market.py` | Panel + calendar + risk model + liquidity (60-day median ADV) + static tables, with views at a day position: ω, σ^ann, regime | `Market` |

### Signals (specs 03–08)

| Module | What it does |
|---|---|
| `sleeves/common.py` | Gaussian ranks, risk-adjusted returns from running sums, sleeve holdings at 10% volatility, risk budgeting |
| `sleeves/beta.py`, `trend.py`, `carry.py`, `country.py`, `sector.py` | The score Z^k of each sleeve at day t (one function `score` each; `carry_table` builds the carry inputs) |
| `signals.py` | Walks the decision days once: Z, holdings h, correlation, σ̂, exposure γ and transfer cost κ per sleeve, holding-week returns, sleeve returns, the shrunk IC (prior 520 weeks, floor 0). Applies the forecast rule `alpha(j, θ, w)` and the sleeve means `mu(j, θ)`. Cached in `data/processed/` under a hash of the inputs |

### Week inputs (specs 09, 10)

| Module | What it does | Main names |
|---|---|---|
| `scenarios.py` | Filtered historical simulation (six steps, multiplier capped at 3), kernel weights ψ on log-VIX distance and age, re-centring on α (D8), sampling (mean-matched), weighted VaR and CVaR | `RawPool`, `raw_pool`, `ScenarioSet`, `sample`, `weighted_cvar` |
| `limits.py` | The 24 limit rows B⁺, B⁻ (leverage, capital, net exposure by class and currency, both signs), trade caps v̄, position caps x̄, the per-instrument risk cap (D10), x̄^eff | `Limits`, `limit_matrices`, `caps`, `build_limits` |
| `costs.py` | Half-spread and fees, the linear impact allowance used in the optimization (D12), the realized √-impact cost, daily short-ETF fee, roll cost | `optimization_costs`, `realized_cost`, `trade_cost` |

### Optimization (specs 11–13)

| Module | What it does | Main names |
|---|---|---|
| `models/build.py` | Sparse model builder with named blocks of variables and rows; `Model` is the immutable LP/MILP | `ModelBuilder`, `Model` |
| `models/solve.py` | HiGHS wrapper (dual simplex by default; interior point with crossover on request; MILP), Clarabel QP wrapper, `QPForm` to re-solve a QP with new P and q (progressive hedging) | `solve_lp`, `solve_model_qp`, `QPForm`, `Result` |
| `models/common.py` | `WeekInputs` (everything a method sees at a decision) and the first-stage block (5), (6a), (6b) shared by every model | `WeekInputs`, `add_first_stage` |
| `models/chance.py` | Joint chance constraint: Form A (big-M MILP) and Form B (CVaR approximation), the plain LP, breach probability | `solve_form_a`, `solve_form_b`, `solve_plain` |
| `models/twostage.py` | Two-stage LP with forced-trade recourse and λ·CVaR; static variant; MV; evaluation of a fixed book; WS, EEV, VSS, EVPI | `solve`, `mean_value`, `evaluate`, `value_of_information` |
| `models/meanvar.py` | Baseline B3, mean–variance QP with the same first stage | `solve` |
| `models/tree.py` | Two-regime transition matrix, outcome sets drawn from past weeks (4 + 4 by next regime, re-centred on μ, redrawn while an arbitrage exists), the scenario tree | `build_tree`, `ScenarioTree`, `OutcomeSet`, `has_arbitrage` |
| `models/multistage.py` | Sleeve-allocation model on a tree (units: bp of W0): extensive form, one LP per path for progressive hedging, the Markov stage problems for SDDP; history, D15 root mapping, drift | `SleeveData`, `solve_extensive`, `path_problems`, `SleeveMarkov`, `root_mapping` |
| `models/ph.py` | Progressive hedging with fixed or adaptive penalty (Zehtabian–Bastin rules); all paths solved as one block-diagonal QP; status Converged / Wrong / Limit / Infeasible | `ProgressiveHedging`, `extensive_with_na` |
| `models/sddp.py` | SDDP with cuts per (stage, regime), exact upper bound by full tree evaluation, statistical bound | `SDDP`, `SDDPResult` |
| `models/farmer.py` | The farmer problem (Birge and Louveaux): the validation case of the three algorithms | `solve_extensive`, `scenario_problems`, `FarmerMarkov` |

### Methods (spec 14)

| Module | What it does |
|---|---|
| `baselines.py` | B1 (equal-risk mix, volatility scaling, uniform cut, trade caps) and the forced-trade LP used to measure breaches |
| `methods.py` | `Settings` (every tunable value, defaults from `config.yaml`, replaced by `results/selected.json`), `Engine` (market, signals, regimes, a cache of scenario pools), `WeekContext` (one decision: α, `WeekInputs`, pool, seeded sample), and the seven methods `B1`, `B2`, `B3`, `CC`, `SP`, `SP-CVaR`, `SP-MS` plus `ZERO` (all cash, for the identity check). `make(name)` builds one |

### Backtest and measures (specs 14, 15)

| Module | What it does |
|---|---|
| `backtest.py` | Daily accounting from the decision of the first week to the end of the period: PnL = NAV·rf + Σ N·r, ETF notionals grow at total return, fees and roll cost each day; at each decision the method's book; at the next close the trade and its realized cost. Records weekly rows (turnover, cost, leverage, capital, breaches, model-consistent breach, method info) and the books. `BacktestState` hands the end of validation to the test run. Refuses the test period without `allow_test` |
| `metrics.py` | Weekly returns, Sharpe, Sortino, drawdown, CVaR, the D17 score and the admissible selection rule, intervals, sleeve and asset contributions, all Table 6/8 measures, tick loss (E0), optional Sharpe-difference test and deflated Sharpe |

### Experiments (spec 15)

An **experiment** answers one question about the models with one fixed protocol. "E" means
experiment, the **number** is the family of questions, and a **letter** separates the parts of a
family. The report never prints these codes; it uses section titles. This part links the two.

| Family | Question of the family |
|---|---|
| E0 | How should the scenarios be built? (needed before everything else) |
| E1 | Model 1: does the chance constraint work? |
| E2 | Model 2 (two stages): how many scenarios (a), what are they worth (b), how much risk aversion (c), does fund size matter (d)? |
| E3 | Model 3 (multistage): which algorithm (a), how many stages (b), are the trees stable (c)? |
| E4 | Which of the seven methods is best in the end? |
| E5 | Do the conclusions survive other assumptions? (optional, **not run**) |

The *grids* have no number: they only tune B3 and CC, with the same protocol as E2c.

#### Where each experiment is in the report

Section, table and figure numbers are those of `reports/main.pdf`. The files in `results/tables/`
have an older numbering, so `table3_chance` is **Table 4** of the report.

| Code | Name | Report section | Report table or figure | File in `results/tables/` | Setting it selects |
|---|---|---|---|---|---|
| E0 | Scenario settings | 3 (paragraph "Weights") | text only | `table6_b_tau` | b = 0.15, τ = ∞ |
| E1 | Chance constraint | 5.2 | Table 4 | `table3_chance` | Form A; admissible ε = 1%, 5%, 10% |
| E2a | Sample size | 5.3 | Table 5, Figure 1 | `table4_saa` | N = 100 |
| E2b | VSS and EVPI | 5.4 | Table 6, top | `table5_vss` | none |
| E2c | Risk aversion and recourse | 5.5 | Table 7, Figure 2 | `table6_lambda` | λ = 0.05 |
| E2d | VSS against fund size | 5.4 | Table 6, bottom | `table5b_vss_size` | none |
| grids | Tuning of B3 and CC | 5.1 ("Chosen settings"); B3's candidates in 4.1 | text only | `table6_lambda_mv`, `table6_eps` | λ_mv = 2, ε = 1% |
| farmer | Check of the algorithms on a known problem | 4.5 (last paragraph) | text only | none (`results/e3a/farmer.json`) | none |
| E3a | Algorithms for Model 3 | 5.6 | Table 8, Figure 3 | `table7_algorithms` | none |
| E3b | Value of more stages | 5.7 ("More stages") | Table 9 | `table6_H` | H = 4, λ_ms = 0.05 |
| E3c | Tree quality | 5.7 ("Tree quality") | Figure 4 | none (`results/e3c/summary.csv`) | none |
| E4 | Final comparison | 5.8 | Table 10, Figure 5 | `table8_validation`, `table8_test` | none |
| E5 | Robustness | not in the report | none | none | none |

Read from the report side:

| Report section | Experiments behind it |
|---|---|
| 3 Scenarios | E0 |
| 4.5 Algorithms | farmer check |
| 4.6 The seven methods and the backtest | no experiment: it defines the backtest and the score used by E2c, the grids, E3b and E4 |
| 5.1 Set-up | the 24 dates (E1, E2a, E2d); the settings chosen by E0, E1, E2a, E2c, the grids and E3b |
| 5.2 Chance constraint | E1 |
| 5.3 Sample size | E2a |
| 5.4 Value of the stochastic solution and of perfect information | E2b, E2d |
| 5.5 Risk aversion | E2c |
| 5.6 Algorithms for the multistage model | E3a |
| 5.7 Tree quality and the value of more stages | E3c, then E3b |
| 5.8 Final comparison | E4 |

#### Three kinds of protocol

| Protocol | How it works | Used by |
|---|---|---|
| **Single dates** | Solve one week at a time on chosen validation dates, always starting from cash. The usual set is the **24 dates**: 12 calm and the 12 with the highest VIX. | E1, E2a, E2d (24 dates); E3a (4 dates); E3c (12 dates) |
| **Validation backtest** | Run a method week after week over 2013–2019: each week starts from the book left by the week before, and real costs are paid. | E0 (B1's book), E2c, grids, E4; E2b reuses the weeks of an E2c run; E3b uses a simpler simulation with the five sleeves only |
| **Test backtest** | The same over 2020–2026, once, with frozen settings. | E4 only |

**The score.** Where backtests choose a setting (E2c, grids, E3b), the winner has the highest score S:
with m the mean weekly excess return and C the CVaR of the weekly loss, S = m/C if m ≥ 0 and
S = m·C if m < 0. A candidate must also have at least half the volatility of B1 (in E3b: of an equal mix
of the five sleeves), so that "always hold cash" cannot win.

#### Order of execution

The numbers are **not** the running order: each step needs settings chosen by earlier ones.

```
E0 ──► E2a ──► E1 ──► E2c ──► E2b, E2d ──► grids ──► E3b ──► E3a, E3c ──► E4 validation ──► freeze ──► E4 test
b, τ    N      form,    λ     (measure     λ_mv, ε   H, λ_ms  (measure     (seven methods)   selected    (once)
             allowed ε         only)                           only)                          .json
```

- E2b comes after E2c because it reuses E2c's λ = 0 backtest (method SP) and the selected λ.
- E3b comes before E3a because E3a uses the λ_ms that E3b selects.
- "Measure only" means that the experiment reports numbers and changes no setting.

#### Each experiment in detail

**E0: scenario settings** (`e0.py`, `scripts/10_e0.py` → `results/e0/`)
- *Question.* Which past weeks should count most when building scenarios? b says how close the past VIX must
  be to today's; τ says how fast old weeks lose weight.
- *What it does.* Runs B1 over 2013–2019. For each of the 364 weeks and each of 16 pairs (b, τ), it
  forecasts the 5% VaR of B1's book from the weighted scenarios and compares it with what happened.
- *Measure.* Tick loss: the standard error measure for a quantile forecast (lower is better).
- *Result.* b = 0.15 and τ = ∞. The worst pair is only about 3% worse, so the choice matters little.
- *Also.* A table that compares φ = 0.90, 0.94 and 0.97 for the volatility formula on 2008–2012
  (`qlike.csv`); φ stays at 0.94.

**E1: chance constraint** (`e1.py`, `scripts/12_e1.py` → `results/e1/`)
- *Question.* If Model 1 promises "a limit is broken with probability at most ε", is it true on scenarios it
  has not seen? What does the promise cost?
- *What it does.* On the 24 dates, with N = 250 scenarios and ε = 1%, 5% and 10%, solves Form A (exact,
  MILP), Form B (safer CVaR approximation, LP) and the same model without the constraint.
- *Measure.* Breach probability on the whole scenario pool, cost in bp, solve time.
- *Selects.* The form for the backtest (A, if its median time is below 20 s) and the admissible ε (mean breach
  probability at most 2ε). All three ε pass; the final ε is chosen later, by the grids.

**E2a: sample size** (`e2a.py`, `scripts/11_e2a.py` → `results/e2a/`)
- *Question.* How many scenarios N does Model 2 need?
- *What it does.* On the 24 dates at λ = 0.05, draws 20 samples for each N = 100, 250, 500, 1000, 2000,
  in two ways: *plain* (random draw) and *mean-matched* (shifted so that its mean is exactly α). Each sampled
  solution is compared with the exact optimum on the whole pool.
- *Measure.* Gap = true cost of the sampled book minus the true optimum, in bp.
- *Selects.* The smallest N with a mean gap below 0.5 bp and a mean time below 10 s, on mean-matched samples:
  N = 100. (CC keeps N = 250.)

**E2b: VSS and EVPI** (`run_e2b` in `e2b.py`, `scripts/14_e2b_e2d.py` → `results/e2b/`)
- *Question.* Is it worth using many scenarios instead of the average one (VSS)? What would a perfect forecast
  be worth (EVPI)?
- *What it does.* At each of the 365 validation decisions, starts from the book SP held that week and solves
  three problems: RP (all scenarios), EEV (plan for the average week, then face all scenarios) and WS (know the
  scenario in advance).
- *Measure.* VSS = EEV − RP and EVPI = RP − WS; also VSS_λ (the same with the CVaR term) and the VSS on the
  whole pool. It checks that WS ≤ RP ≤ EEV every week.
- *Result.* VSS almost 0, VSS_λ about 15 bp, EVPI about 750 bp per week.

**E2c: risk aversion and recourse** (`e2c.py`, `scripts/13_e2c.py` → `results/e2c/`)
- *Question.* How much weight λ should the CVaR get? Does planning forced trades (recourse) help?
- *What it does.* Ten validation backtests of Model 2: λ = 0, 0.02, 0.05, 0.1, 0.2, each *with recourse* and
  *static* (no second-stage trades allowed).
- *Result.* λ = 0 with recourse **is** the method SP. The best score among λ > 0 with recourse gives
  SP-CVaR: λ = 0.05. From λ = 0.1 the book is empty every week.

**E2d: VSS against fund size** (`run_e2d` in `e2b.py`, `scripts/14_e2b_e2d.py` → `results/e2d/`)
- *Question.* Forced trades are cheap for a $100 million fund. Does the VSS grow for a larger one?
- *What it does.* On the 24 dates, computes VSS, EVPI and the share of scenarios with a forced trade for
  $100 million, $1 billion and $5 billion.
- *Result.* No: the VSS stays near zero, because the liquidity caps also make the book smaller.

**Grids: tuning of B3 and CC** (`grids.py`, `scripts/15_grids.py` → `results/grids/`)
- *Question.* Which risk aversion λ_mv for B3, and which ε for CC?
- *What it does.* One validation backtest for each λ_mv = 2, 5, 10, 20, 50 and for each ε allowed by E1.
- *Selects.* The best score: λ_mv = 2 and ε = 1%.

**Farmer check** (`farmer_check` in `e3.py`, run at the start of E3a → `results/e3a/farmer.json`)
- *Question.* Is the code of progressive hedging (PH) and SDDP correct?
- *What it does.* Solves the farmer problem of Birge and Louveaux, whose answer is known. The run
  stops with an error if PH or SDDP misses it.

**E3a: algorithms** (`run_e3a` in `e3.py`, `scripts/21_e3a_e3c.py` → `results/e3a/`)
- *Question.* Which algorithm solves Model 3 best: the extensive form (one large LP, exact), PH or SDDP?
- *What it does.* All three on the same 512-path trees (H = 3) for 2 calm and 2 stress dates; PH with three
  fixed and three adaptive penalties. Then larger trees (1,728 and 4,096 paths) on two of the dates.
- *Measure.* Iterations, time, gap to the exact optimum, final status.
- *Result.* SDDP converges on every tree in under 3 s; PH often stops far from the optimum.

**E3b: value of more stages** (`run_e3b` in `e3.py`, `scripts/20_e3b.py` → `results/e3b/`)
- *Question.* Is it useful to plan 2, 3 or 4 weeks ahead instead of 1?
- *What it does.* Runs Model 3 alone each week of 2013–2019, moving money between the five sleeves and cash,
  for 16 settings: H = 1, 2, 3, 4 and λ_ms = 0, 0.01, 0.02, 0.05. It does not trade the 30 instruments.
- *Selects.* The best score: H = 4 and λ_ms = 0.05, used by SP-MS. All 16 settings lost money.

**E3c: tree quality** (`run_e3c` in `e3.py`, `scripts/21_e3a_e3c.py` → `results/e3c/`)
- *Question.* Trees are drawn at random. Does another draw give the same decision?
- *What it does.* Builds 20 independent trees on each of 12 dates (H = 3) and compares the optimal values and the
  first decisions. It uses λ_ms = 0, not the selected 0.05, because at 0.05 almost every answer is
  "all cash" and the test would say nothing (decision I21 in `progress.md`).
- *Result.* All 20 trees of a date agree: one same sleeve on 9 dates, only cash on the other 3.

**E4: final comparison** (`e4.py`, `scripts/40_e4.py` → `results/e4/`)
- *Question.* Which of B1, B2, B3, CC, SP, SP-CVaR and SP-MS is best after all costs?
- *What it does.* (1) Runs the seven methods with their selected settings on validation. (2) `freeze`
  (`scripts/30_select.py`) locks the settings and the code version in `selected.json`. (3) `run_test`
  runs 2020–2026 **once**, starting from the final books of the validation run. It refuses to start if the settings are not
  frozen, the code has changed, or the test was already done.
- *Measure.* Return, Sharpe ratio, volatility, drawdown, CVaR, turnover, costs, weeks above a limit.

**E5: robustness** (`run_e5` in `e4.py`, `scripts/50_e5.py` → `results/e5/`)
- *Question.* Would the conclusions change with a $1 billion fund, 50% margin on long ETFs, no
  risk cap per instrument, double futures margins, double costs, or equally weighted scenarios? (Planned for B1 and SP-CVaR only.)
- *Status.* **The code exists, but the experiment was not run**: there is no `results/e5/` and nothing about it in
  the report. It is optional and can never select a setting.

#### Modules

| Module | Contains | Writes to `results/` |
|---|---|---|
| `experiments/common.py` | `Context` (market, signals, config, settings, quick flag), `load_context`, the 24 dates, the code version, the ledger (`open_trial` before a backtest, `close_trial` after), `validation_run`, selected settings, `pmap` (process pool) | `selected.json`; also `RESEARCH_LOG.md` at the root |
| `experiments/e0.py` | E0 | `e0/` |
| `experiments/e1.py` | E1 | `e1/` |
| `experiments/e2a.py` | E2a | `e2a/` |
| `experiments/e2b.py` | E2b and E2d | `e2b/`, `e2d/` |
| `experiments/e2c.py` | E2c | `e2c/` |
| `experiments/grids.py` | B3 and CC grids | `grids/` |
| `experiments/e3.py` | Farmer check, E3a, E3b, E3c | `e3a/`, `e3b/`, `e3c/` |
| `experiments/e4.py` | `freeze`, E4 (validation and the single test run), E5 | `e4/`, `e5/` |

Most folders hold `raw.csv` (one row per solve), `summary.csv` (averages) and, when the
experiment selects a setting, `choice.json`. In quick mode every experiment writes under `results/quick/`
and selects nothing.

### Report and entry points

| Module | What it does |
|---|---|
| `report/tables.py` | Tables 1–8 as CSV and LaTeX (booktabs), from `results/` only (Tables 1–2 from the data) |
| `report/figures.py` | Figures 1–5 and three extra figures as PDF and PNG, fixed colour per method, direct end labels |
| `cli.py` | Shared `--quick` and `--processes` options of the scripts |
| `scripts/run_folder.py` | For the notebook: creates `runs/<date>_<time>/` and redirects every output path there, in worker processes too; runs each step once with the settings selected so far; replays the test run under its guard; compares a run with the submitted results |
| `scripts/report_view.py` | For the notebook: rebuilds the report's tables, figures and PDF from a results folder and shows them (uses scripts 91 and 92) |

## 3. One weekly decision, end to end

```
backtest.run(engine, method, "validation")
  for each traded decision j (day position t = cal.dec_pos[j]):
    accrue daily PnL up to the close of t                       backtest.accrue, costs.daily_short_fee, roll_cost
    x0 = notionals / NAV
    wk = engine.week(j, NAV, x0, state)                         methods.WeekContext
      wk.alpha()          alpha from Z, IC, sigma-hat           signals.Signals.alpha
      wk.inputs()         limits, caps, costs, Sigma            limits.build_limits, costs.optimization_costs
      wk.sample(alpha, N) pool at t, re-centred, seeded sample  scenarios.raw_pool(...).pool, scenarios.sample
    out = method.solve(wk)                                      models.* (HiGHS / Clarabel)
    next close: trade to the target, pay the realized cost      costs.realized_cost_parts
  weekly rows, daily frame, books -> BacktestResult             backtest.BacktestResult.save
```

Everything a method sees at t_j is computed from data up to the close of t_j: the test
`test_no_look_ahead` removes every row after t_j and checks that all seven books are unchanged.

## 4. Conventions

- **Indices.** `t` or `d` is a position in the daily panel; `j` is the index of a decision day
  (`cal.decision[j]`, `signals.pos[j] = t`). Instruments are always in the order of `universe.TICKERS`.
- **Units.** Books, trades, limits and costs are fractions of NAV; returns are weekly excess
  returns; the multistage model works in basis points of W0 = 10,000 (D19); tables report bp of NAV.
- **Parameters.** Every value comes from `config.yaml`; a test fails if the main constants are
  typed in `src/`. Values selected on validation live in `results/selected.json` and are read by
  `current_settings`.
- **Randomness.** Only `seeds.rng(labels...)`; the weekly sample of every method uses the labels
  (date, "weekly-sample", replication, N).
- **Solvers.** HiGHS dual simplex for every LP (interior point without crossover was inaccurate on
  the large pool LP), HiGHS branch and bound for Form A, Clarabel for QPs; one thread each.
- **The vault.** `Market.load()` never holds a row after 2019-12-31; only `e4.run_test` loads the
  test period, once, after `freeze`.
- **Style.** Python 3.12, type hints, dataclasses for data, ruff (line length 110) for lint and format.

## 5. Tests

`tests/` mirrors the specs: `test_data_risk` (01, 02), `test_sleeves_signals` (03–08),
`test_scenarios` (09), `test_limits_costs` (10), `test_solvers` (16), `test_static_models` (11, 12,
14), `test_multistage` (13), `test_metrics` (14, 15), `test_backtest` (14), `test_experiments` (15),
`test_seeds_config` (16). `conftest.py` provides the market fixtures and a one-instrument toy week
used by the golden cases. Tests that need the panel are marked `data`; slow ones `slow`. Tests never
write to the real ledger or `results/` (they use a temporary folder).

## 6. Adding something

- **A method:** a class with `name` and `solve(wk) -> MethodOutput` in `methods.py`, added to
  `make`; the backtest, metrics and report need no change.
- **An experiment:** a module in `experiments/` with `run(ctx) -> dict`, writing under
  `ctx.out(name)`, each validation backtest through `validation_run` (it writes the ledger line);
  a thin script in `scripts/` and a cell in the notebook.
- **A parameter:** in `config.yaml` with its source; read it through `cfg.<section>.<name>`.
