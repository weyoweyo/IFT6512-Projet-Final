"""Fixed parameters of the study that the texts name. A test compares each one with ``config.yaml``.

The settings that validation chose are not here: they are read from the results bundle.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

# name -> (key in config.yaml, value). In a text, «name» is replaced by the value as text.
PARAMETERS: Mapping[str, tuple[str, float]] = MappingProxyType(
    {
        "phi": ("vol.phi", 0.94),
        "theta": ("alpha.theta", 0.5),
        "prior_weeks": ("alpha.ic_prior_weeks", 520),
        "correlation_days": ("cov.window", 504),
        "sleeve_volatility": ("sleeves.vol_target", 0.10),
        "b1_volatility": ("b1.vol_target", 0.10),
        "steps": ("scenarios.steps", 6),
        "multiplier_cap": ("scenarios.multiplier_cap", 3.0),
        "leverage": ("limits.leverage", 4.0),
        "cash_floor": ("limits.c_min", 0.10),
        "class_cap": ("limits.class_cap", 1.5),
        "currency_cap": ("limits.currency_cap", 0.5),
        "reference_volatility": ("limits.sigma_ref", 0.15),
        "volume_days": ("liquidity.adv_window", 60),
        "trade_share": ("liquidity.trade_share", 0.10),
        "position_multiple": ("liquidity.position_multiple", 5.0),
        "risk_cap": ("liquidity.risk_cap", 0.5),
        "impact": ("costs.impact_k", 0.7),
        "allowance": ("costs.allowance_trade_share_of_nav", 0.01),
        "short_fee": ("costs.short_fee_annual", 0.005),
        "etf_fee_per_share": ("costs.etf_fee_per_share", 0.005),
        "futures_fee": ("costs.futures_fee_per_contract", 2.5),
        "M": ("penalties.M", 0.05),
        "M0": ("penalties.M0", 1.0),
        "beta": ("risk.beta", 0.95),
        "gap_bp": ("saa.gap_bp", 0.5),
        "time_s": ("saa.time_s", 10.0),
        "mip_seconds": ("solver.mip_time_backtest", 60.0),
        "tree_cap_floor": ("multistage.min_leverage_cap", 0.05),
        "ph_iterations": ("ph.max_iter", 500),
        "vix_stress": ("regime.vix_stress", 25.0),
        "nav": ("fund.nav", 1e8),
    }
)
LISTS: Mapping[str, tuple[str, tuple[float, ...]]] = MappingProxyType(  # the lists of candidates
    {
        "b": ("scenarios.b_grid", (0.15, 0.30, 0.50, float("inf"))),
        "tau": ("scenarios.tau_grid", (504, 1260, 2520, float("inf"))),
        "lam": ("risk.lambda_grid", (0.0, 0.02, 0.05, 0.1, 0.2)),
        "eps": ("risk.epsilon_grid", (0.01, 0.05, 0.10)),
        "lam_mv": ("risk.lambda_mv_grid", (2.0, 5.0, 10.0, 20.0, 50.0)),
        "n": ("saa.n_grid", (100, 250, 500, 1000, 2000)),
        "H": ("multistage.horizon_grid", (1, 2, 3, 4)),
        "lam_ms": ("multistage.lambda_ms_grid", (0.0, 0.01, 0.02, 0.05)),
    }
)


def value(name: str) -> float:
    return PARAMETERS[name][1]
