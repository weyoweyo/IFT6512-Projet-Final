"""What a solved book means: its loss in every scenario, the parts of its objective, and what it would
be worth to know more.

The losses and the value of information come from the study's own functions. Every method is judged by
the same rule on the same scenarios of its week: the forced trades after a broken limit are the cheapest
ones, and the forecast is that of the fund. The parts of the objective are those that the method itself
saw: SP-MS solves its week with the sleeve weights and the leverage cap that its tree gave.
"""

from __future__ import annotations

from types import MappingProxyType

import numpy as np

from spmm.methods import WeekContext
from spmm.models import twostage
from spmm.models.chance import breach_matrix
from spmm.models.multistage import root_mapping

from ..ports import Decision, Information, Judged

ABOVE = 1e-9  # a limit is broken by more than rounding, as in the study
BP = 1e4


def judged(week: WeekContext, decision: Decision, n: int) -> Judged:
    inp = week.inputs()
    scen = week.sample(inp.alpha, n)
    x = decision.book
    today = float(inp.c @ np.abs(x - inp.x0) + inp.f @ np.maximum(-x, 0.0))
    loss, penalty = twostage.recourse_losses(inp, scen, x, 1.0 + scen.R @ x - today)
    broken = breach_matrix(x, inp, scen).max(axis=1) > ABOVE
    return Judged(loss, broken, penalty > ABOVE, MappingProxyType(_terms(week, decision)))


def _terms(week: WeekContext, decision: Decision) -> dict[str, float]:
    """The objective of the method in its parts, in basis points of NAV for one week."""
    info, st, method = decision.info, week.settings, decision.request.method
    alpha, x = week.alpha(), decision.book
    if method == "SP-MS":
        root = np.array([info[f"ms_a{k}"] for k in range(5)])
        weights, _ = root_mapping(root, week.eng.signals.gamma[week.j], decision.leverage_limit, 0.0)
        alpha = week.alpha(weights)
    inp = week.inputs(alpha=alpha)
    variance = 0.5 * st.lam_mv * float(x @ inp.Sigma @ x) if method == "B3" else 0.0
    cvar = info["lam"] * info["cvar_pred"] if method in ("SP-CVaR", "SP-MS") else 0.0
    parts = {
        "gain_bp": BP * float(alpha @ x),
        "cost_bp": BP * float(inp.c @ np.abs(x - inp.x0)),
        "fee_bp": BP * float(inp.f @ np.maximum(-x, 0.0)),
        "variance_bp": BP * variance,
        "cvar_bp": BP * cvar,
    }
    objective = float(info.get("obj_bp", np.nan))  # B1 minimizes nothing
    known = sum(v for name, v in parts.items() if name != "gain_bp") - parts["gain_bp"]
    return parts | {"later_bp": objective - known, "objective_bp": objective}


def information(week: WeekContext) -> Information:
    """VSS and EVPI of this week (``twostage.value_of_information``), and the VSS with the price on CVaR."""
    st, inp = week.settings, week.inputs()
    scen = week.sample(inp.alpha, st.n)
    found = twostage.value_of_information(inp, scen)
    averse = 0.0
    if st.lam > 0:  # the exact objective of the book of the average scenario, minus the smallest one
        averse = twostage.evaluate(inp, scen, found.x_mv, st.lam, st.beta, exact=True)
        averse -= twostage.solve(inp, scen, st.lam, st.beta).obj
    return Information(
        scenarios=st.n,
        lam=st.lam,
        rp=BP * found.RP,
        eev=BP * found.EEV,
        ws=BP * found.WS,
        vss=BP * found.VSS,
        evpi=BP * found.EVPI,
        vss_lam=BP * averse if st.lam > 0 else None,
        distance=float(np.abs(found.x_sp - found.x_mv).sum()),
    )
