# How the code is organised

This file is for someone who reads the code beside the report. It answers four questions:

1. How do the pieces fit together? (Sections 1 and 2)
2. Which function implements each equation of the report? (Sections 3 and 4)
3. What does each module contain? (Section 5)
4. What does each experiment do, and where is it in the report? (Section 6)

Sections 7 to 11 describe the result files, the scripts, the conventions, the tests and how to extend the code.
Section 12 describes the demo app in `app/`, which is not part of the graded report.
`README.md` explains how to install and run the project. Section, table, figure and equation numbers are those of the
final report (`reports/main.tex`).

All the models, the data processing, the backtest and the experiments are in the Python package `spmm`
(`src/spmm/`, about 7,000 lines). The scripts and the notebook call this package. The code that writes the tables, the
figures and the quoted numbers of the report is in three scripts (91, 92, 93), outside the package, so that a change of
layout does not change the version of the code that was frozen before the test run.

**Where to start reading:** `config.yaml` (the parameters), `methods.py` (the seven methods, a few lines each),
`models/twostage.py` (the main model), `backtest.py` (the weekly loop), then one experiment, for example
`experiments/e2c.py`.

---

## 1. The layers

```
raw data ─► daily panel ─► volatilities, scores, forecast α ─► limits, costs, scenarios of the week
                                                                              │
                                                                              ▼
report ◄─ tables, figures ◄─ experiments ◄─ weekly backtest ◄─ seven methods ◄─ optimization models
```

A module imports only from its own layer or from the layers above it in this table. So the models know nothing of the
backtest, and the backtest knows nothing of the experiments.

| # | Layer | Modules | Design notes |
|---|---|---|---|
| 0 | Foundations | `paths`, `config`, `seeds`, `universe` | 16 |
| 1 | Data | `data/download`, `data/calendar`, `data/panel` | 01 |
| 2 | Market state | `risk`, `market`, `costs` | 02, 10 |
| 3 | Signals | `sleeves/*`, `signals` | 03 to 08 |
| 4 | Inputs of the week | `limits`, `scenarios` | 09, 10 |
| 5 | Optimization | `models/*` | 11 to 13 |
| 6 | Methods | `baselines`, `methods` | 14 |
| 7 | Backtest and measures | `backtest`, `metrics` | 14, 15 |
| 8 | Experiments | `experiments/*` | 15 |
| 9 | Report and command line | `report/*`, `cli` | 16, 17 |

"Design notes" are the notes written before the code (kept outside git); the code quotes them as "spec 12", for
example. 01 data; 02 volatility and correlation; 03 scores and forecast; 04 BETA; 05 TREND; 06 CARRY; 07 COUNTRY;
08 SECTOR; 09 scenarios; 10 limits and costs; 11 Model 1; 12 Model 2; 13 Model 3 and its algorithms; 14 simple methods
and backtest; 15 experiments; 16 software; 17 report. The codes D1 to D21 and I1 to I26 in the comments and the notes are
numbered decisions, listed in `memory.md` §5 and `progress.md` §4.

---

## 2. One weekly decision, from start to end

```
backtest.run(engine, method, "validation")
  for each decision j (day t = cal.dec_pos[j] of the panel):
    daily gains, fees and interest up to the close of t         backtest.accrue, costs.daily_short_fee, costs.roll_cost
    x0 = positions / NAV                                        the book held now
    wk = engine.week(j, NAV, x0, state)                         methods.WeekContext: everything known at the close of t
    out = method.solve(wk)                                      one of the seven methods; it uses:
        wk.alpha()              forecast α                          signals.Signals.alpha
        wk.inputs()             limits, caps, costs, covariance     limits.build_limits, costs.optimization_costs
        wk.sample(alpha, N)     N scenarios from the pool of t      scenarios.raw_pool, RawPool.pool, scenarios.sample
        a model in models/      solved by HiGHS or Clarabel         models.solve
    next close: trade to the chosen book and pay the full cost  costs.realized_cost_parts
  result: one row per week, one row per day, the books          backtest.BacktestResult
```

A method sees only data up to the close of day t. The test `test_no_look_ahead` removes all later rows on five random
weeks and checks that the seven books do not change.

To take one decision by hand (it needs the data, about 7 seconds):

```python
import numpy as np
from spmm.experiments.common import load_context
from spmm.methods import METHODS, make
from spmm.universe import TICKERS

ctx = load_context()  # market, signals and the frozen settings
week = ctx.engine().week(ctx.j_of("2015-08-26"), 1e8, np.zeros(30), {})  # date, NAV, book held (all cash)
for name in METHODS:
    x = make(name).solve(week).x  # the new book, in shares of NAV
    print(name, {k: round(float(v), 2) for k, v in zip(TICKERS, x) if abs(v) > 0.005})
```

On this stress week, B2, CC and SP buy Treasury futures up to a limit and sell the S&P 500 (`ZT=F` 6.19, `ZF=F` 2.05,
`ZN=F` 1.0 to 1.2, `ES=F` −0.27); B3 holds three positions, B1 holds 27; SP-CVaR and SP-MS stay in cash.

---

## 3. From the report to the code

| Report | What | Function | Test |
|---|---|---|---|
| 2.1 | daily excess returns, repair of the futures series | `data/panel.build_panel`, `repaired_futures_return` | `test_bill_rate_golden` (the bill rate only; the repair has no test) |
| 2.1 | decision days and periods | `data/calendar.decision_days`, `Calendar` | `test_calendar_examples_and_counts` |
| (1) | volatility forecast σ̂ | `risk.ewma_variance`, `RiskModel.build` | `test_ewma_step_golden`, `test_volatility_floor` |
| 2.2; 4.1 | correlation C_t; covariance Σ̂_t | `risk.ledoit_wolf_correlation`, `RiskModel.weekly_cov` | `test_ledoit_wolf_matches_sklearn` |
| 2.2 | risk-adjusted gain g_i, rank score rk | `sleeves/common.risk_adjusted_return`, `grank` | `test_gaussian_ranks` |
| 2.2 | scores Z of the five sleeves | `score` in `sleeves/beta`, `trend`, `carry`, `country`, `sector` | `test_risk_budget_golden`, `test_trend_golden`, `test_carry_rank_golden`, `test_country_and_sector_golden` |
| (2) | information coefficient | `signals.Signals._information_coefficients`, `shrink_ic` | `test_pooled_slope_and_shrinkage`, `test_ic_has_no_look_ahead` |
| (3) | forecast α | `signals.Signals.alpha` | `test_alpha_and_mu_golden` |
| 2.3 | the 24 limits B⁺, B⁻; the caps v̄, x̄ | `limits.limit_matrices`, `caps`, `build_limits` | `test_usage_golden`, `test_caps_golden` |
| 2.3 | cost c and fee f in the models; full cost | `costs.optimization_costs`; `costs.realized_cost`, `daily_short_fee`, `roll_cost` | `test_cost_goldens` |
| (4) | six-day recursion, multiplier σ_d | `scenarios.fhs_paths`, `multiplier`, `raw_pool` | `test_recursion_golden` |
| (5) | weights ψ_d | `scenarios.kernel_weights` | `test_kernel_golden` |
| 3 | re-centring on α; sampling | `scenarios.RawPool.pool`; `scenarios.sample` | `test_recentring_golden`, `test_sampling_seed_and_mean_match` |
| (6) | NAV V_s and limit use G_s after the week | `models/chance.breach_matrix`; variables `V` in the models | `test_form_a_golden` |
| (7) | today's constraints | `models/common.add_first_stage` | in every model test |
| (8) | B1, equal-risk rule | `baselines.b1` | `test_b1_scaling_golden` |
| (9) | B2, mean-value model | `models/twostage.mean_value` | `test_two_stage_goldens` |
| (10) | B3, mean–variance model | `models/meanvar.solve` | `test_b3_unconstrained_book` |
| (11) | Model 1, Forms A and B | `models/chance.build_model`, `big_m`, `solve_form_a`, `solve_form_b` | `test_form_a_golden`, `test_form_b_golden` |
| 4.2 | breach probability on the whole pool | `models/chance.breach_probability` | |
| (12) | Model 2, two stages | `models/twostage.build_model`, `solve` | `test_two_stage_goldens`, `test_cvar_goldens`, `test_static_variant` |
| 4.3 | RP, EEV, WS, VSS, EVPI | `models/twostage.value_of_information` | `test_two_stage_goldens` |
| 4.3 | true cost F of a given book | `models/twostage.evaluate`, `recourse_losses` | `test_cvar_fast_evaluation_bounds_exact` |
| 4.4 | scenario tree | `models/tree.transition_matrix`, `draw_set`, `has_arbitrage`, `build_tree` | `test_shapes`, `test_arbitrage_flag`, `test_real_tree_shape_and_moments` |
| (13) | Model 3, extensive form | `models/multistage.extensive_form`, `solve_extensive` | `test_toy_tree` |
| 4.4 | from the tree to the book (SP-MS) | `models/multistage.root_mapping`, `methods.SPMS` | `test_sp_ms_state_survives_the_hand_over` (the saved state only; `root_mapping` has no test) |
| (14) | progressive hedging | `models/multistage.path_problems`, `models/ph.ProgressiveHedging.run` | `test_farmer_progressive_hedging` |
| (15) | stopping test, ρ_ref; adaptive rule | `ph.ProgressiveHedging.run`, `initial_penalty`; `adaptive_update` | `test_farmer_progressive_hedging` |
| 4.5 | SDDP | `models/multistage.SleeveMarkov`, `models/sddp.SDDP` | `test_farmer_sddp`, `test_real_tree_sddp_bounds` |
| 4.5 | farmer problem | `models/farmer`, `experiments/e3.farmer_check` | `test_farmer_extensive_form` |
| 4.6 | weekly backtest | `backtest.run`, `accrue` | `test_accounting_golden`, `test_reconciliation_and_determinism`, `test_no_look_ahead` |
| 4.6 | score S, rule of choice | `metrics.score`, `metrics.select` | `test_score_goldens`, `test_selection_rule` |
| 5.8 | measures of Table 10; difference of two Sharpe ratios | `metrics.measures`; `metrics.sharpe_difference_test` | `test_drawdown_golden`, `test_sharpe_ratio_and_difference` |

**Equation numbers inside the code.** The names of the constraint blocks and some comments still use the numbers of the
*interim* report, because the code was frozen before the final report was written:

| In the code | In the final report |
|---|---|
| "IR eq. 2" (weights of the scenarios) | (5) |
| (5), (6a), (6b) | (7) |
| (3) to (9) | (11) |
| (10) to (15) | (12) |
| (16) to (20) | (13) |

---

## 4. Symbols of the report and names in the code

| Report | Code | Report | Code |
|---|---|---|---|
| x₀, x⁺, x⁻ | `x0`, `xp`, `xm` | λ, λ_mv, λ_ms | `lam`, `lam_mv`, `lam_ms` |
| u⁺, u⁻ | `up`, `um` | ε; ϑ; β | `eps`; `theta`; `beta` |
| v⁺, v⁻ | `vp`, `vm` | N (scenarios) | `n`; `n_chance` for Model 1 |
| g⁺, g⁻ | `gp`, `gm` | b, τ | `b`, `tau` |
| ζ₀; ζ_s | `zeta0`; `zs` | H | `H` |
| η; z_s | `eta`; `z` | χ (log of the VIX) | `chi` |
| B⁺, B⁻ | `Bp`, `Bm` | σ̂ (weekly) | `sig_hat` |
| x̄, v̄ | `xbar`, `vbar` | Z, IC, α | `Z`, `IC`, `alpha` |
| c, f | `c`, `f` | q_{k,t} (weights of the sleeves) | `weights` |
| M, M₀; big M̄ | `M`, `M0`; `big_m` | γ_k, κ_k | `gamma`, `kappa` |
| r_s, σ_s, p_s | `R`, `sigma`, `p` | a_k (root allocation) | `a` |
| V_s | `V` | y⁺, y⁻; w | `yp`, `ym`; `w` |
| ω | `omega` | ρ; π (progressive hedging) | `rho`; `pi` |

---

## 5. Modules

### Layer 0: foundations

| Module | What it does | Main names |
|---|---|---|
| `paths.py` | the folders of the project, `RESEARCH_LOG.md` and `results/selected.json` | `ROOT`, `RAW`, `PROCESSED`, `RESULTS`, `ensure` |
| `config.py` | reads `config.yaml` into read-only sections; `override` returns a changed copy | `Config`, `default_config` |
| `seeds.py` | seeds built from labels (date, experiment, replication) with SHA-256, so a random draw never depends on the order of the computations | `seed_of`, `rng` |
| `universe.py` | the 30 instruments in a fixed order (0 to 29), their classes and currencies, the instruments of each sleeve | `TICKERS`, `IX`, `UNIVERSE`, `SLEEVES`, `IS_ETF` |

### Layer 1: data

| Module | What it does | Main names |
|---|---|---|
| `data/download.py` | downloads the raw files once and records their SHA-256 hashes | `download_all`, `verify_manifest` |
| `data/calendar.py` | decision days (last trading day from Monday to Wednesday), execution days, period of each decision | `Calendar`, `decision_days`, `VALIDATION`, `TEST` |
| `data/panel.py` | daily panel: excess returns, repair of the futures series when the contract changes, bill rate, prices, volume, VIX, inputs of CARRY. It also holds the **vault**: without `allow_test`, the panel stops at 31 December 2019 | `build_panel`, `load_panel`, `Panel`, `check_vault`, `VaultError`, `big_moves` |

### Layer 2: market state

| Module | What it does | Main names |
|---|---|---|
| `risk.py` | daily variance (φ = 0.94), weekly volatility with its floor, standardized returns, shrunk correlation, covariance; comparison of three values of φ | `RiskModel`, `ewma_variance`, `ledoit_wolf_correlation`, `qlike_table` |
| `market.py` | panel, calendar, risk model, median daily volume and hand-typed tables together, seen from one day | `Market` |
| `costs.py` | spread and fee; constant cost per unit used in the models; full cost with square-root impact; short fee; cost of rolling futures | `optimization_costs`, `realized_cost_parts`, `daily_short_fee`, `roll_cost` |

### Layer 3: signals

| Module | What it does |
|---|---|
| `sleeves/common.py` | the two shared tools (risk-adjusted gain, rank score), the portfolio of a sleeve at 10% volatility, equal-risk weights |
| `sleeves/beta.py`, `trend.py`, `carry.py`, `country.py`, `sector.py` | the score of each sleeve on one day (one function `score` each); `carry_table` prepares the yearly carry |
| `signals.py` | goes through the decision days once and stores the scores, the sleeve portfolios, the IC, the exposure γ and the moving cost κ of each sleeve, and the returns of the sleeves. Then gives the forecast `alpha(j, theta, weights)` and the mean return of each sleeve `mu(j, theta)`, before the sleeve's own trading costs. Saved in `data/processed/` under a hash of the parameters |

### Layer 4: inputs of the week

| Module | What it does | Main names |
|---|---|---|
| `limits.py` | the 24 limits as two matrices, the largest trade and position of each instrument. Rows: 0 leverage; 1 capital; 2 to 4 net equity, Treasury and commodity exposure; 5 to 12 the eight currencies; 13 to 23 the same net exposures with the opposite sign | `Limits`, `limit_matrices`, `caps`, `build_limits` |
| `scenarios.py` | the pool of scenarios of a day, its weights, the shift to α, the sample; weighted VaR and CVaR | `RawPool`, `raw_pool`, `ScenarioSet`, `sample`, `weighted_cvar` |

### Layer 5: optimization

| Module | What it does | Main names |
|---|---|---|
| `models/build.py` | builds a sparse model from named blocks of variables and constraints | `ModelBuilder`, `Model` |
| `models/solve.py` | calls HiGHS (LP, MILP) and Clarabel (QP); `QPForm` solves a QP again with new values, for progressive hedging | `solve_lp`, `solve_model_qp`, `QPForm`, `Result` |
| `models/common.py` | `WeekInputs`: everything a model sees at a decision; today's constraints, shared by all models | `WeekInputs`, `add_first_stage` |
| `models/chance.py` | Model 1: Form A (MILP), Form B (LP with CVaR), the same model without the constraint, breach probability | `solve_form_a`, `solve_form_b`, `solve_plain`, `breach_probability` |
| `models/twostage.py` | Model 2: with or without recourse, mean-value version, cost of a given book, VSS and EVPI | `solve`, `mean_value`, `evaluate`, `value_of_information` |
| `models/meanvar.py` | B3, the mean–variance model | `solve` |
| `models/tree.py` | chain of the two market states; draws of past weeks (shifted to the mean of the sleeves, drawn again, at most 50 times, while an arbitrage exists); the tree. Outcomes per node (to calm + to stress): H = 1, 256 + 256; H = 2, 11 + 11 then 12 + 11; H = 3, 4 + 4 at each stage; H = 4, 3 + 2 three times, then 2 + 2 | `build_tree`, `ScenarioTree`, `SHAPES`, `has_arbitrage` |
| `models/multistage.py` | Model 3 on a tree, in basis points of today's wealth (10,000): one large LP; one LP per path for progressive hedging; one LP per stage and state for SDDP; from the root allocation to the book of SP-MS | `solve_extensive`, `path_problems`, `SleeveMarkov`, `root_mapping`, `SleeveData` |
| `models/ph.py` | progressive hedging with a fixed or adaptive penalty; all the paths are solved together as one block-diagonal QP. Final status: `Converged`, `Wrong` (stopped away from the optimum), `Limit` (iterations used up), `Infeasible` (the paths still disagree, or the solver failed): letters C, W, L, N of Table 8 | `ProgressiveHedging`, `adaptive_update`, `PHResult` |
| `models/sddp.py` | SDDP with one set of cuts per stage and market state, the exact upper bound on the whole tree, the statistical bound | `SDDP`, `SDDPResult` |
| `models/farmer.py` | the farmer problem of Birge and Louveaux in the three forms | `solve_extensive`, `scenario_problems`, `FarmerMarkov` |

### Layer 6: methods

| Module | What it does |
|---|---|
| `baselines.py` | B1; and the cheapest trades that bring a book back inside its limits (used only to measure breaches) |
| `methods.py` | `Settings` (every value that can be chosen: defaults of `config.yaml`, replaced by `results/selected.json`); `Engine` (market, signals, a memory of the last pools); `WeekContext` (one decision); the classes `B1`, `B2`, `B3`, `CC`, `SP`, `SPMS`, and `Zero` (always cash, for a test). `SP(lam=0)` is SP, `SP()` is SP-CVaR. `make(name)` builds one |

### Layer 7: backtest and measures

| Module | What it does |
|---|---|
| `backtest.py` | the weekly loop of Section 2 with daily accounts. `BacktestState` passes the end of validation on to the test run. Refuses the test period without `allow_test` |
| `metrics.py` | return, Sharpe ratio, drawdown, CVaR, turnover, costs and all the other measures of Tables 7 and 10; the score S and the rule of choice; the test of the difference between two Sharpe ratios; the loss of a VaR forecast (E0) |

### Layer 8: experiments

See Section 6.

### Layer 9: report and command line

| Module | What it does |
|---|---|
| `report/tables.py` | the 14 tables of `results/tables/` (CSV and LaTeX), read from `results/`; the first two come from the data |
| `report/figures.py` | Figures 1 to 5 and three extra ones in `results/figures/`; one fixed colour per method |
| `cli.py` | the options `--quick` and `--processes` shared by the scripts |

---

## 6. Experiments

An **experiment** answers one question about the models with one fixed protocol. "E" means experiment, the **number** is
the family of questions, and a **letter** separates the parts of a family. The report never prints these codes; it uses
section titles. This section links the two.

| Family | Question of the family |
|---|---|
| E0 | How should the scenarios be built? (needed before everything else) |
| E1 | Model 1: does the chance constraint work? |
| E2 | Model 2 (two stages): how many scenarios (a), what are they worth (b), how much risk aversion (c), does fund size matter (d)? |
| E3 | Model 3 (multistage): which algorithm (a), how many stages (b), are the trees stable (c)? |
| E4 | Which of the seven methods is best in the end? |
| E5 | Do the conclusions survive other assumptions? (optional, **not run**) |

Four pieces of work have a name instead of a number. The *grids* only tune B3 and CC, with the same protocol as E2c.
*E3a without the CVaR term*, *E3a with the adaptive rule as published* and *draws* are checks added at the two final
reviews, after the test run: they use validation dates only and select nothing.

### 6.1 Where each experiment is in the report

The files in `results/tables/` have an older numbering, so `table3_chance` is **Table 4** of the report.

| Code | Name | Report section | Report table or figure | File in `results/tables/` | Setting it selects |
|---|---|---|---|---|---|
| E0 | Scenario settings | 3 (paragraph "Weights") | text only | `table6_b_tau` | b = 0.15, τ = ∞ |
| E1 | Chance constraint | 5.2 | Table 4 | `table3_chance` | Form A; allowed ε = 1%, 5%, 10% |
| E2a | Sample size | 5.3 | Table 5, Figure 1 | `table4_saa` | N = 100 |
| E2b | VSS and EVPI | 5.4 | Table 6, top | `table5_vss` | none |
| E2c | Risk aversion and recourse | 5.5 | Table 7, Figure 2 | `table6_lambda` | λ = 0.05 |
| E2d | VSS against fund size | 5.4 | Table 6, bottom | `table5b_vss_size` | none |
| grids | Tuning of B3 and CC | 5.1 ("Settings chosen on validation"); candidates of B3 in 4.1 | text only | `table6_lambda_mv`, `table6_eps` | λ_mv = 2, ε = 1% |
| farmer | Check of the algorithms on a known problem | 4.5 (last paragraph) | text only | none (`results/e3a/farmer.json`) | none |
| E3a | Algorithms for Model 3 | 5.6 | Table 8, Figure 3 | `table7_algorithms` | none |
| E3a, λ_ms = 0 | The same without the CVaR term | 5.6 (one paragraph) | text only | none (`results/e3a_lambda0/summary.csv`) | none |
| E3a, published rule | The adaptive runs of PH with the rule exactly as published | 5.6 (two sentences) | text only | none (`results/e3a_published_rule/summary.csv`) | none |
| E3b | Value of more stages | 5.7 ("More stages") | Table 9 | `table6_H` | H = 4, λ_ms = 0.05 |
| E3c | Tree quality | 5.7 ("Tree quality") | Figure 4, blue | none (`results/e3c/raw.csv`) | none |
| E4 | Final comparison | 5.8 | Table 10, Figure 5 | `table8_validation`, `table8_test` | none |
| draws | Other random draws, thin trees, costs inside the sleeves | 5.7 and 5.8 ("The luck of the draw") | Figure 4, orange; text | none (`results/draws/*.csv`) | none |
| E5 | Robustness | not in the report | none | none | none |

Read from the report side:

| Report section | Experiments behind it |
|---|---|
| 3 Scenarios | E0 |
| 4.5 Algorithms for the multistage model | farmer check |
| 4.6 The weekly backtest and the choice of settings | no experiment: it defines the backtest and the score used by E2c, the grids, E3b and E4 |
| 5.1 Set-up | the 24 dates (E1, E2a, E2d); the settings chosen by E0, E1, E2a, E2c, the grids and E3b |
| 5.2 Chance constraint | E1 |
| 5.3 Sample size | E2a |
| 5.4 Value of the stochastic solution and of perfect information | E2b, E2d |
| 5.5 Risk aversion | E2c |
| 5.6 Algorithms for the multistage model | E3a, with and without the CVaR term; the adaptive rule as published |
| 5.7 Tree quality and the value of more stages | E3c, E3b, then three parts of *draws* (`trees`, `outcomes`, `sleeves`) |
| 5.8 Final comparison | E4, then the part `books` of *draws* |

### 6.2 Three kinds of protocol

| Protocol | How it works | Used by |
|---|---|---|
| **Single dates** | Solve one week at a time on chosen validation dates, always starting from cash. The usual set is the **24 dates**: 12 calm ones and the 12 with the highest VIX. | E1, E2a, E2d (24 dates); E3a (4 dates); E3c and *draws* (12 dates) |
| **Validation backtest** | Run a method week after week over 2013–2019: each week starts from the book left by the week before, and the full modelled costs are paid. | E0 (book of B1), E2c, grids, E4, *draws*. E2b reuses the weeks of an E2c run. E3b and a part of *draws* use a simpler simulation with the five sleeves only |
| **Test backtest** | The same over 2020–2026, with frozen settings. | E4 only |

**The score.** Where backtests choose a setting (E2c, grids, E3b), the winner has the highest score S: with m the mean
weekly excess return and C the CVaR of the weekly loss, S = m/C if m ≥ 0 and S = m·C if m < 0. A candidate must also have
at least half the volatility of B1 (in E3b: of an equal mix of the five sleeves), so that "always hold cash" cannot win.

### 6.3 Order of execution

The numbers are **not** the running order: each step needs settings chosen by earlier ones.

```
E0 ──► E2a ──► E1 ──► E2c ──► E2b, E2d ──► grids ──► E3b ──► E3a, E3c ──► E4 validation ──► freeze ──► E4 test
b, τ    N      form,    λ     (measure     λ_mv, ε   H, λ_ms  (measure     (seven methods)   selected    (once)
             allowed ε         only)                           only)                          .json
```

- E2b comes after E2c because it reuses E2c's λ = 0 backtest (method SP) and the selected λ.
- E3b comes before E3a because E3a uses the λ_ms that E3b selects.
- "Measure only" means that the experiment reports numbers and changes no setting.
- *Draws* comes after the E4 validation, whose results are its first draw. No later experiment depends on it, but Figure 4
  and the numbers quoted in Sections 5.7 and 5.8 of the report use its files.

### 6.4 Each experiment in detail

**E0: scenario settings** (`e0.py`, `scripts/10_e0.py` → `results/e0/`)
- *Question.* Which past weeks should count most when building scenarios? b says how close the past VIX must be to today's;
  τ says how fast old weeks lose weight.
- *What it does.* Runs B1 over 2013–2019. For each of the 364 weeks and each of 16 pairs (b, τ), it forecasts the 5% VaR of
  B1's book from the weighted scenarios and compares it with what happened.
- *Measure.* Tick loss: the standard error measure for a quantile forecast (lower is better).
- *Result.* b = 0.15 and τ = ∞. The worst pair is only about 3% worse, so the choice matters little.
- *Also.* A table that compares φ = 0.90, 0.94 and 0.97 for the volatility formula on 2008–2012 (`qlike.csv`); φ stays at
  0.94.

**E1: chance constraint** (`e1.py`, `scripts/12_e1.py` → `results/e1/`)
- *Question.* If Model 1 promises "a limit is broken with probability at most ε", is it true on the whole pool of
  scenarios, most of which it has not seen? What does the promise cost?
- *What it does.* On the 24 dates, with N = 250 scenarios and ε = 1%, 5% and 10%, solves Form A (exact, MILP), Form B (safer
  CVaR approximation, LP) and the same model without the constraint.
- *Measure.* Breach probability on the whole pool (1,372 to 2,878 scenarios), cost in bp, solve time.
- *Selects.* The form for the backtest (A, if its median time is below 20 s) and the allowed ε (mean breach probability at
  most 2ε). All three ε pass; the final ε is chosen later, by the grids.

**E2a: sample size** (`e2a.py`, `scripts/11_e2a.py` → `results/e2a/`)
- *Question.* How many scenarios N does Model 2 need?
- *What it does.* On the 24 dates at λ = 0.05, draws 20 samples for each N = 100, 250, 500, 1,000 and 2,000, in two ways:
  *plain* (random draw) and *mean-matched* (shifted so that its mean is exactly α). Each sampled solution is compared with
  the exact optimum on the whole pool.
- *Measure.* Gap = true cost of the sampled book minus the true optimum, in bp.
- *Selects.* The smallest N with a mean gap below 0.5 bp and a mean time below 10 s, on mean-matched samples: N = 100. (CC
  keeps N = 250.)
- *Limit.* On these dates the best book at λ = 0.05 is empty, so the test says little about N for a book that is not empty.

**E2b: VSS and EVPI** (`run_e2b` in `e2b.py`, `scripts/14_e2b_e2d.py` → `results/e2b/`)
- *Question.* Is it worth using many scenarios instead of the average one (VSS)? What would a perfect forecast be worth
  (EVPI)?
- *What it does.* At each of the 365 validation decisions, starts from the book SP held that week and solves three
  problems: RP (all scenarios), EEV (plan for the average week, then face all scenarios) and WS (know the scenario in
  advance).
- *Measure.* VSS = EEV − RP and EVPI = RP − WS; also VSS_λ (the same with the CVaR term) and the VSS on the whole pool. It
  checks that WS ≤ RP ≤ EEV every week.
- *Result.* VSS almost 0, VSS_λ about 15 bp, EVPI about 750 bp per week.

**E2c: risk aversion and recourse** (`e2c.py`, `scripts/13_e2c.py` → `results/e2c/`)
- *Question.* How much weight λ should the CVaR get? Does planning forced trades (recourse) help?
- *What it does.* Ten validation backtests of Model 2: λ = 0, 0.02, 0.05, 0.1, 0.2, each *with recourse* and *static* (no
  second-stage trades allowed).
- *Result.* λ = 0 with recourse **is** the method SP. The best score among the allowed λ > 0 with recourse (Section 6.2: at
  least half the volatility of B1) gives SP-CVaR: λ = 0.05. From λ = 0.1 the book is empty every week. The static version did
  no worse: it lost a third to a half as much, a difference within noise.

**E2d: VSS against fund size** (`run_e2d` in `e2b.py`, `scripts/14_e2b_e2d.py` → `results/e2d/`)
- *Question.* Forced trades are cheap for a $100 million fund. Does the VSS grow for a larger one?
- *What it does.* On the 24 dates, computes VSS, EVPI and the share of scenarios with a forced trade for $100 million,
  $1 billion and $5 billion.
- *Result.* No: the VSS stays near zero, because the liquidity caps also make the book smaller.

**Grids: tuning of B3 and CC** (`grids.py`, `scripts/15_grids.py` → `results/grids/`)
- *Question.* Which risk aversion λ_mv for B3, and which ε for CC?
- *What it does.* One validation backtest for each λ_mv = 2, 5, 10, 20, 50 and for each ε allowed by E1.
- *Selects.* The best score: λ_mv = 2 and ε = 1%.

**Farmer check** (`farmer_check` in `e3.py`, run at the start of E3a → `results/e3a/farmer.json`)
- *Question.* Is the code of progressive hedging (PH) and SDDP correct?
- *What it does.* Solves the farmer problem of Birge and Louveaux, whose answer is known (−108,390). The run stops with an
  error if PH or SDDP misses it.

**E3a: algorithms** (`run_e3a` in `e3.py`, `scripts/21_e3a_e3c.py` → `results/e3a/`)
- *Question.* Which algorithm solves Model 3 best: the extensive form (one large LP, exact), PH or SDDP?
- *What it does.* All three on the same 512-path trees (H = 3) for 2 calm and 2 stress dates; PH with three fixed and three
  adaptive penalties. Then larger trees (1,728 and 4,096 paths) on two of the dates.
- *Measure.* Iterations, time, gap to the exact optimum, final status.
- *Result.* SDDP converges on every tree in under 3 s. PH converges on the two 2018 dates (except with the smallest fixed
  penalty) and has trouble on the two others.

**E3a without the CVaR term** (`scripts/22_e3a_lambda0.py` → `results/e3a_lambda0/`)
- *Question.* On the trees of E3a the best plan is to hold cash, an easy answer. Do the conclusions hold when the best plan
  takes risk?
- *What it does.* Repeats the 512-path part of E3a on the same four dates, trees and penalties with λ_ms = 0. This check was
  added at the final review, after the test run. It uses validation dates only and selects nothing.
- *Result.* SDDP again finds the optimum, in 8 to 29 iterations. The best plan takes risk on two of the dates (2.6 and 2.8
  times the wealth in TREND). PH does much better than in E3a: it never stops at a wrong point, and all 12 runs of the
  adaptive rule end within 0.006 bp of the optimum (10 converge, 2 reach 500 iterations), against 3 of 12 runs that converge
  with a fixed penalty. So the wrong stops of the adaptive rule in E3a come from the CVaR term.

**E3a with the adaptive rule as published** (`scripts/24_ph_published_rule.py` → `results/e3a_published_rule/`)
- *Question.* The adaptive rule of the package differs from the paper of Zehtabian and Bastin (2016) in two tests (see
  "Known weak points", Section 9). Do the wrong stops of E3a come from this difference?
- *What it does.* Runs the 24 adaptive runs again (four dates, three starting penalties, with λ_ms = 0.05 and with
  λ_ms = 0) with the two tests of the paper. The script holds a copy of the loop of `ProgressiveHedging.run`; a test
  checks that the copy, with the package's tests, gives the same iterations as the package. This check was added at the
  second final review, after the test run. It uses validation dates only and selects nothing.
- *Result.* No. With the CVaR term the six wrong stops remain (23 to 58 bp from the optimum, on 2013-01-02 and
  2015-08-26) and the six other runs converge. Without it, 11 of the 12 runs converge within 0.006 bp and one stops
  0.19 bp away (2018-12-26, start 5×). Table 8 and Figure 3 of the report keep the runs of the package.

**E3b: value of more stages** (`run_e3b` in `e3.py`, `scripts/20_e3b.py` → `results/e3b/`)
- *Question.* Is it useful to plan 2, 3 or 4 weeks ahead instead of 1?
- *What it does.* Runs Model 3 alone each week of 2013–2019, moving money between the five sleeves and cash, for 16 settings:
  H = 1, 2, 3, 4 and λ_ms = 0, 0.01, 0.02, 0.05. It does not trade the 30 instruments.
- *Selects.* The best score among the allowed settings (Section 6.2): H = 4 and λ_ms = 0.05, used by SP-MS. No setting beat
  cash: 4 of the 16 always held cash and the other 12 lost against it.
- *Limit.* All the trees have about 512 paths, so a longer one has fewer outcomes per node (512, 22 to 23, 8, 4 to 5). The
  experiment therefore mixes two effects: planning further ahead, and seeing fewer possible weeks. See *draws* below.

**E3c: tree quality** (`run_e3c` in `e3.py`, `scripts/21_e3a_e3c.py` → `results/e3c/`)
- *Question.* Trees are drawn at random. Does another draw give the same decision?
- *What it does.* Builds 20 independent trees on each of 12 dates (H = 3) and compares the optimal values and the first
  decisions. It uses λ_ms = 0, not the selected 0.05, because at 0.05 almost every answer is "all cash" and the test would
  say nothing (decision I21 in `progress.md`).
- *Result.* All 20 trees of a date agree: the same single sleeve on 9 dates, only cash on the other 3. This is true for H = 3
  and λ_ms = 0 only; at the setting of SP-MS the trees are not stable (see *draws* below).

**E4: final comparison** (`e4.py`, `scripts/40_e4.py` → `results/e4/`)
- *Question.* Which of B1, B2, B3, CC, SP, SP-CVaR and SP-MS is best after all costs?
- *What it does.* (1) Runs the seven methods with their selected settings on validation. (2) `freeze` (`scripts/30_select.py`)
  locks the settings and the code version in `selected.json`. (3) `run_test` runs 2020–2026, starting from the final books of
  the validation run. It refuses to start if the settings are not frozen, if the code has changed, or if the test was
  already done. README, Section 5.3, tells how the test was run.
- *Measure.* Return, Sharpe ratio, volatility, drawdown, CVaR, turnover, costs, weeks above a limit.

**Draws: the luck of the draw, thin trees, missing costs** (`scripts/23_random_draws.py` → `results/draws/`)
- *Why.* Every other result of the report comes from one set of random numbers, called draw 0. Five methods use random
  numbers: a sample of scenarios each week (B2, CC, SP, SP-CVaR, SP-MS) and a tree (SP-MS). This check was added at the final
  review.
- *What it does.* Four parts, each with its own CSV file:

| Part | Question | What it does | Result |
|---|---|---|---|
| `books` | Do the five methods give the same result with other random numbers? | Repeats their validation backtest with four other base seeds: 20 backtests, tag `draws` in the research log | For B2, SP and CC, yes: the Sharpe ratio moves by 0.1 at most. For the two others, no: −1.02 to −0.37 for SP-CVaR, −0.78 to −0.04 for SP-MS |
| `trees` | Is the first decision stable at the setting that SP-MS uses? | E3c again, with H = 4 and λ_ms = 0.05 | No: on 5 of the 12 dates some trees hold only cash and others ask for a leverage of up to 4 |
| `outcomes` | Do longer horizons take risk because of the horizon, or because their trees are thin? | The simulation of E3b with H = 1 and 2 and only 4, 8 or 16 outcomes per node | Both count. With H = 2, the model holds only cash in 7% of the weeks with 8 outcomes per node, and in every week with 16 or 22 |
| `sleeves` | Was H = 4 a lucky choice? What do the trading costs *inside* the sleeves change, which Model 3 does not see? | The simulation of E3b at λ_ms = 0.05 with H = 3 and 4 and five draws; then H = 4 with these costs taken off the forecast | H = 3 scores better in each of the four other draws. With the costs taken off, the model holds only cash in every week |

**E5: robustness** (`run_e5` in `e4.py`, `scripts/50_e5.py` → `results/e5/`)
- *Question.* Would the conclusions change with a $1 billion fund, 50% margin on long ETFs, no risk cap per instrument, double
  futures margins, double costs, or equally weighted scenarios? (Planned for B1 and SP-CVaR only.)
- *Status.* **The code exists, but the experiment was not run**: there is no `results/e5/` and nothing about it in the report.
  It is optional and can never select a setting.

### 6.5 The modules of the experiments

| Module | Contains | Writes to `results/` |
|---|---|---|
| `experiments/common.py` | `Context` (market, signals, parameters, settings, quick flag), `load_context`, the 24 dates, the code version, the ledger (`open_trial` before a backtest, `close_trial` after), `validation_run`, the selected settings, `pmap` (worker processes) | `selected.json`; also `RESEARCH_LOG.md` in the project folder |
| `experiments/e0.py` | E0 | `e0/` |
| `experiments/e1.py` | E1 | `e1/` |
| `experiments/e2a.py` | E2a | `e2a/` |
| `experiments/e2b.py` | E2b and E2d | `e2b/`, `e2d/` |
| `experiments/e2c.py` | E2c | `e2c/` |
| `experiments/grids.py` | grids of B3 and CC | `grids/` |
| `experiments/e3.py` | farmer check, E3a, E3b, E3c | `e3a/`, `e3b/`, `e3c/` |
| `experiments/e4.py` | `freeze`, E4 (validation and test), E5 | `e4/`, `e5/` |

The three checks added after the test run are in `scripts/22_e3a_lambda0.py`, `scripts/23_random_draws.py` and
`scripts/24_ph_published_rule.py`, outside the package, because the package was already frozen. In quick mode every experiment writes under `results/quick/` and selects nothing.

---

## 7. The result files

| File | Content |
|---|---|
| `<experiment>/raw.csv` (e1, e2a, e2b, e2d, e3b, e3c) | one row per solve, or per week |
| `<experiment>/summary.csv` | averages, or one row per candidate |
| `<experiment>/choice.json` (e0, e1, e2a, e2c, e3b, grids) | the selected setting and how it was chosen |
| `e0/tickloss.csv`, `e0/qlike.csv` | loss of the 16 pairs (b, τ); comparison of three values of φ |
| `grids/b3.csv`, `grids/cc.csv` | measures of each candidate λ_mv and ε |
| `e3a/summary.csv`, `e3a/history.parquet`, `e3a/farmer.json` | one row per solve; one row per iteration; the farmer check |
| `e4/validation.csv`, `e4/test.csv` | all the measures of the seven methods |
| `draws/books.csv` | the same measures for five methods and five random draws |
| `draws/trees.csv`; `draws/sleeves.csv`, `draws/outcomes.csv` | first decision of each tree; one row per weekly simulation of Model 3 alone |
| `selected.json` | the settings, the date of each choice, the freeze and the test run |

Each backtest (in `e0/b1/`, `e2c/lam…/`, `grids/b3_…/`, `grids/cc_…/`, `e4/<method>_validation/` and `e4/<method>_test/`) has
its own folder:

| File | Content |
|---|---|
| `weekly.parquet` | one row per decision: dates, NAV, use of the limits before and after, `breach` (the week starts above a limit), forced trades, turnover, cost, leverage, and the details given by the method (columns `m_…`) |
| `daily.parquet` | one row per day: NAV, gain, interest, short fee, roll cost, trading costs |
| `books.npz` | arrays (weeks × 30): `x0` held before, `target` chosen, `executed` after trading, `trade` in dollars; and `contrib` (days × 30), the gain of each instrument |
| `measures.json` | the measures of `metrics.measures` (validation runs only; those of the test are in `e4/test.csv`) |
| `meta.json` | method, period, settings, and the final state passed on to the test run |

Other folders of `results/`: `tables/` and `figures/` (in git), `quick/` (small runs), `logs/` (output of the submitted runs),
`e4/test_attempt1/` (the first test attempt, which stopped), `e3c_lam_ms_0.05/` (E3c at λ_ms = 0.05),
`e3a_lambda0/` and `e3a_published_rule/` (the two extra checks of E3a), `report_draft.pdf` (an old draft, not the
submitted report).

---

## 8. Scripts and notebook

Most scripts are a few lines: they read the options, call one function of the package and print the result. README,
Section 5.2, lists them all with their order and options. These files contain more code:

| File | What it does |
|---|---|
| `scripts/22_e3a_lambda0.py` | E3a again with λ_ms = 0, using the functions of `experiments/e3.py` |
| `scripts/23_random_draws.py` | the four parts of *draws* (Section 6.4), one function each |
| `scripts/24_ph_published_rule.py` | the adaptive runs of E3a again with the rule as published: a copy of the loop of `models/ph.py` with the two tests of the paper |
| `scripts/91_report_tables.py` | turns the CSV files of `results/tables/` into the rows of the report's tables (`reports/tables/*.tex`): choice of columns, rounding, units |
| `scripts/92_report_figures.py` | draws the five figures of the report from the raw results (`reports/figures/*.pdf`), with labels adapted to the printed page |
| `scripts/93_report_numbers.py` | recomputes the numbers quoted in the sentences of the report (`reports/tables/text_numbers.csv`), one function per section |
| `scripts/run_folder.py` | for the notebook: creates `runs/<date>_<time>/` and sends every output there, in the worker processes too; runs each step once; replays the test period under its conditions; compares a run with the submitted results |
| `scripts/report_view.py` | for the notebook: rebuilds the tables, figures, quoted numbers and PDF from a folder of results and shows them (uses 91, 92 and 93) |

`scripts/run_all.sh` runs the validation steps in order (it refuses a full run where the settings are frozen). `notebooks/run_project.ipynb` runs the same steps, then rebuilds the
report section by section.

---

## 9. Conventions

- **Indices.** `t` or `d` is a day (a row of the panel); `j` is a decision (`cal.dec_pos[j]` is its day). The instruments
  are always in the order of `universe.TICKERS`.
- **Units.** Books, trades, limits and costs are shares of NAV; returns are weekly excess returns; Model 3 works in basis
  points of today's wealth (W₀ = 10,000); tables give bp of NAV.
- **Parameters.** They are in `config.yaml` with their sources; a test checks that the main ones are typed nowhere else in
  `src/`. The settings chosen on validation are in `results/selected.json` and are read by `current_settings`. A few
  technical constants stay in the code: the shapes of the trees (`models/tree.SHAPES`), the tolerances of the solvers and
  the sizes of the quick runs.
- **Parameters explained.** `config_commented.yaml` holds the same values with a longer explanation of each one. It is for
  reading only: no program uses it, and it is not part of the code version.
- **Random draws.** Only through `seeds.rng(labels…)`. In a given week, all methods with the same N get the same sample.
- **Solvers.** HiGHS dual simplex for every LP, branch and bound for Form A, Clarabel for the QPs; one thread each.
- **The vault.** `Market.load()` never holds a row after 31 December 2019, unless it is called with `allow_test=True`. Only
  `e4.run_test` does this in the project. (`e4.run_e5` could also do it; it was not run, and `scripts/50_e5.py` no longer
  offers the option.)
- **Style.** Python 3.12, type hints, data classes, `ruff` with lines of at most 110 characters.

**Known weak points.** The code is kept exactly as it was for the test run (code version `8f17b30aafa2`), so nothing below
was corrected. Four of them change how the results must be read, and the report says so:

- Model 3 uses the forecast of each sleeve *before* the sleeve's own trading costs (`models/tree.py` shifts the outcomes to
  `Signals.mu`). It is therefore too optimistic (report, Section 5.7).
- A longer tree has fewer outcomes per node (`models/tree.SHAPES`), so E3b does not measure the horizon alone (Section 5.7).
- The repair of the futures series missed two contract changes, the file of the Bank of Japan rate stops in January
  2025, and one price of the 2-year future is doubtful (report, Section 6; [data/NOTES.md](data/NOTES.md)).
- The adaptive penalty rule of progressive hedging (`adaptive_update` in `models/ph.py`) is not exactly the rule of
  Zehtabian and Bastin (2016). Step 1 of the paper compares the penalty term with the mean over the paths of
  |f_s + π_s'(X_s − X̂_s)|; the code computes this mean without the absolute value (`lagr` in `ProgressiveHedging.run`).
  In Model 3 the mean is negative as long as the plan expects a gain, so the test always holds and Steps 2 and 3 of
  the rule are never reached. The code also skips Step 2 at the first iteration (`dD_prev` starts at `None`).
  `scripts/24_ph_published_rule.py` repeats the adaptive runs with the paper's tests: the conclusion of Section 5.6
  stays (report, Section 5.6; Section 6.4 above).

The others change no result, or by a negligible amount:

- Constraint names carry the equation numbers of the interim report (Section 3).
- `config.yaml` says that no number is typed elsewhere: see "Parameters" above for the exceptions. Four of its keys are not
  read by the code: `fund.n_instruments`, `solver.lp_tolerance`, `solver.threads` and `multistage.outcomes_per_regime`.
- The docstring of `data/__init__.py` names a module `raw` that does not exist (the raw files are read in `data/download.py`
  and `data/panel.py`).
- Four other docstrings and one comment are not exact. `spmm/__init__.py` lists B1–B3 under `baselines` (B2 is in
  `models/twostage.py`, B3 in `models/meanvar.py`). `report/__init__.py` says "from results/ alone" (Tables 1 and 2 also
  need the prepared data). `experiments/e3.py` says that E3a and E3c use the values selected by E3b (E3a uses only λ_ms, on
  trees with H = 3; E3c uses the λ_ms of `config.yaml`). `config.yaml` points to a file of the design notes, which are not
  in git. The header of `RESEARCH_LOG.md` does not explain the tag `draws` (README, Section 5.4).
- The gap of E2a is measured with the objective that plans forced trades for every scenario (`twostage.evaluate`), which
  is never below the true objective; the difference is at most 0.04 bp.
- Tolerances. HiGHS leaves up to 0.0015 bp on the optimal value of the trees with H = 4. Form A of the chance constraint
  stops at a relative MIP gap of 1e-4 or at the default absolute gap of HiGHS (1e-6, that is 0.01 bp of NAV), whichever
  comes first. PH gets the status "wrong point" when it stops more than 0.1% of
  max(1 bp, |optimum|) from the optimum.
- `metrics.sharpe_difference_test` uses the standard deviation that divides by n, not by n − 1: the Sharpe differences of
  Section 5.8 are larger by about 0.14% of their value.
- The code version covers `src/` and `config.yaml`, not the data nor `uv.lock` (`data/raw/MANIFEST.json` and git cover them).
- The saved signals are named after the parameters and the last date, not after the data. `scripts/01_panel.py` removes them
  each time it rebuilds the panel.
- `e4.run_test` marks the test as done only when the seven methods have finished. This is why the test could be started
  again after its first attempt stopped (README, Section 5.3).
- In E3b, the allocation carried from one week to the next has drifted with returns up to the trade, one day after the
  decision.
- The first trade of the backtest (13 to 20 bp) is paid before the first complete week: it is in the NAV, not in the weekly
  returns. The drawdowns of Table 10 use weekly NAVs.
- The rows `return_2020` and `return_2022` of `table8_test.csv` compound the weeks *decided* in the year; the report quotes
  calendar years.

---

## 10. Tests

| File | What it checks |
|---|---|
| `test_seeds_config.py` | seeds, parameters, no parameter typed in the code |
| `test_data_risk.py` | calendar, bill rate, vault, volatility, correlation |
| `test_sleeves_signals.py` | ranks, the five scores, IC, forecast |
| `test_scenarios.py` | recursion, weights, re-centring, sampling, CVaR |
| `test_limits_costs.py` | limits, caps, costs |
| `test_solvers.py` | LP, MILP and QP on small problems |
| `test_static_models.py` | Models 1 and 2, B1, B3 on a one-instrument example solved by hand |
| `test_multistage.py` | Model 3 on a small tree, farmer problem, trees, SDDP bounds; the loop copied in `scripts/24_ph_published_rule.py` against the package's |
| `test_backtest.py` | accounts, state passed on to the test, no look-ahead, limits, vault, ledger |
| `test_metrics.py` | drawdown, score, rule of choice, intervals |
| `test_experiments.py` | the 24 dates, the ledger, the freeze, the refusals of the test run |

116 tests in all. 24 need the data (marker `data`) and 3 are slow (marker `slow`). "Golden" in a name means that the expected
value was computed by hand or by a separate script. The tests use a temporary folder, never `results/` or the ledger.

---

## 11. How to extend the code

- **A method.** Write a class with a `name` and a function `solve(wk) -> MethodOutput` in `methods.py`; add it to `make` and
  `METHODS`. The backtest and the measures need no change. To show it in the report, add it to the lists of methods in
  `report/figures.py` (script 92 uses that list) and in scripts 91 and 93, and add its column to the table heads in
  `reports/main.tex`.
- **An experiment.** Write a module in `experiments/` with `run(ctx) -> dict` that writes to `ctx.out(name)`. Use
  `validation_run` for each backtest, because it writes the line of the ledger. Add a short script and a cell in the notebook.
- **A parameter.** Add it to `config.yaml` with its source and read it with `cfg.<section>.<name>`.

Any change in `src/` or `config.yaml` changes the code version. The saved test run then no longer matches the code, and
the test cannot be started again without a new freeze.

---

## 12. The demo app

`app/` holds a Streamlit application that explains the study, shows its saved results and lets a visitor run its
models. `README.md` (Section 13) says how to start it. It uses the package `spmm` as it is: it changes no file of
`src/`, `results/` or `data/`, and it cannot open the test period.

The same files run in two places. On a laptop, Streamlit is a small server. On the web, GitHub Pages only hands out
files, so Python, Streamlit and the solvers run inside the browser of the visitor (stlite). This is why the app has no
thread, no waiting call, no network call and writes no file.

### 12.1 The layers of the app

```
views (pages) ─► services (tables, statistics, jobs) ─► ports (questions and value objects)
     │                                                        ▲               ▲
     ▼                                                        │               │
charts (figures)                                 bundle (saved results)   engine (package spmm)
```

An arrow means "imports". A page never opens a file and never imports `spmm`: it asks a *port*, and `wiring.py`, the only
module that knows both sides, gives it the *adapter* that answers. A test checks these rules on every file.

| Folder or file of `app/spmm_app/` | What it holds |
|---|---|
| `ports.py` | The questions that a page can ask (`Results`, `Decisions`, `Backtests`), and the requests of the lab. A request checks itself: a cost multiplier of zero or a date after 2019 cannot be written down |
| `bundle.py` | Adapter 1: reads the saved results in `app/bundle/` and checks the hash of each file |
| `engine/` | Adapter 2, the only door to `spmm`: `stored.py` (24 weeks that can be solved without the market data), `history.py` (the study's engine, where the prepared data are), `weekly.py` (the backtest of `backtest.py`, one week per call), `judge.py` (a book in every scenario, VSS and EVPI), `health.py` (are the code and the solvers those of the study?) |
| `services/` | No drawing here. `results`, `books`, `experiments`, `reliability`, `variants`: tables of the results pages. `cards`, `quoted`, `lessons`: numbers of the texts and of the teaching figures. `decisions`, `lab`: the decision lab. `job`, `bench`, `session`, `backtests`: the backtest lab (steps, session, ledger, comparison). `statistics`: intervals and corrections |
| `charts/` | Every figure (Altair), with one colour per method. `words.py` translates a finished figure |
| `content/` | Fixed texts: the seven method cards, the formulas, the texts of the lab. `language.py` and `zh/`: the Chinese version (12.4) |
| `views/` | One module per page: `study/` (12 pages, and `about.py`), `results/` (8), `lab/` (3). `pages.py` is the menu, `switch.py` the switch between the languages |

### 12.2 Where to look first

| To see | Read |
|---|---|
| how a method is explained | `content/cards/`, one object per method with the same twelve parts; the page is `views/study/methods.py` |
| how a page of results is made | `views/results/scoreboard.py`, then `services/results.py` |
| what happens when *Solve* is pressed | `views/lab/decision.py`, `services/lab.py`, `engine/__init__.py` (`decide`), then `make(method).solve(week)` in the study |
| what happens when *Run* is pressed | `views/lab/backtest.py`, `services/bench.py`, `services/job.py`, `engine/weekly.py`, then `run` of the study's `backtest.py`, one week at a time |

### 12.3 The saved results of the app

`app/bundle/` is a copy of the study's results in small files, written by `app/tools/build_bundle.py` and never by hand.
The script compares what it writes with the tables of the report and stops if a number differs. No price, return or volume
history is in it, because Yahoo's terms do not allow publishing them; the script also tries to work returns back from the
published books, and stops if it can. `app/bundle/lab/` holds the inputs of the 24 weekly decisions of the lab.

### 12.4 The two languages

The app is written in English, and an English text is the key of its translation. A page asks for each text with
`t("…")` (`content/language.py`): an English reader gets the text itself, a Chinese reader the entry of `content/zh/`.
A sentence with numbers has places for them, `t("{count} of {total}", count=1, total=7)`, because the order of the words
differs between the languages.

| Case | What is done |
|---|---|
| a text of a page | an entry of `content/zh/`, one module per part of the app |
| a word that comes with the data ("calm", "2013-07-03 calm") | `known(word)`: an entry, or a pattern of `zh/words.py` |
| a figure | drawn in English, then `charts/words.py` changes the titles, the categories and the tooltips |
| a control | keeps its English value and only shows the Chinese word, so a switch loses no choice |
| a file to download | stays in English |

To change a text, change it in both places: when an English text is edited, its Chinese entry no longer has a key, and a test
names it. `test_app_language.py` checks the entries, `test_app_language_views.py` opens every view in Chinese and looks
for English that was left, `test_app_language_same.py` compares the numbers and the files of the two languages.

### 12.5 Tools and tests

| Command | What it does |
|---|---|
| `bash app/tools/check.sh` | Every check: style, tests of the app, tests of the study, the frozen code version, the site, the test in a browser |
| `uv run python app/tools/build_bundle.py` | Writes `app/bundle/` again and prints what changed (needs `results/` and `data/`) |
| `uv run python app/tools/build_site.py` | Writes the web site into `dist/` |
| `python3 app/tools/serve_site.py` | Serves `dist/` on the machine in the way GitHub Pages does |
| `node app/tools/e2e.mjs` | Walks through the site in a real browser (Chrome; `--browser firefox` or `webkit`): 24 pages, a solve, a backtest, a download, the two languages |

The tests are in `app/tests/`. They compare the app with the study: formulas and quoted numbers with
`reports/main.tex`, saved books solved again from the 24 stored weeks, backtests of the lab with the saved runs. Tests
that need the market data are marked `data` and are skipped where the data are missing, as on GitHub.
`.github/workflows/app.yml` runs the others at each push, builds the site and publishes it.
