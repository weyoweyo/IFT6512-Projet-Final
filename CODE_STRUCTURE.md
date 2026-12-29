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

| Module | Experiment | Writes to `results/` |
|---|---|---|
| `experiments/common.py` | `Context` (market, signals, config, settings, quick flag), `load_context`, the 24 dates, the code version, the ledger (`open_trial` before a backtest, `close_trial` after), `validation_run`, selected settings, `pmap` (process pool) | `selected.json`, `RESEARCH_LOG.md` |
| `experiments/e0.py` | E0: (b, τ) by the tick loss of the B1 book's 5% VaR; QLIKE of φ | `e0/` |
| `experiments/e2a.py` | E2a: sample size N on the 24 dates | `e2a/` |
| `experiments/e1.py` | E1: Forms A and B, admissible ε | `e1/` |
| `experiments/e2c.py` | E2c: λ grid, with and without recourse, validation backtests | `e2c/` |
| `experiments/e2b.py` | E2b: VSS and EVPI along the SP run; E2d: against fund size | `e2b/`, `e2d/` |
| `experiments/grids.py` | B3 (λ_mv) and CC (ε) grids | `grids/` |
| `experiments/e3.py` | Farmer check; E3a (extensive form, PH, SDDP on four trees, and on larger trees of 12 and 16 outcomes per set on two dates); E3c (20 trees on 12 dates, at λ_ms = `experiments.e3c_lam_ms`: I21); E3b (H × λ_ms, weekly sleeve-level simulation, D21) | `e3a/`, `e3c/`, `e3b/` |
| `experiments/e4.py` | `freeze`; E4 validation and the single test run (guarded); E5 robustness | `e4/`, `e5/` |

In quick mode every experiment writes under `results/quick/` and selects nothing.

### Report and entry points

| Module | What it does |
|---|---|
| `report/tables.py` | Tables 1–8 as CSV and LaTeX (booktabs), from `results/` only (Tables 1–2 from the data) |
| `report/figures.py` | Figures 1–5 and three extra figures as PDF and PNG, fixed colour per method, direct end labels |
| `cli.py` | Shared `--quick` and `--processes` options of the scripts |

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
