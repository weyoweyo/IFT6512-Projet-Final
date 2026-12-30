"""The formulas of the study, as KaTeX, cut into lines that a phone can show.

Each formula carries the label that it has in ``reports/main.tex``; a test takes both apart and
compares them, so a formula of the app cannot drift from the report.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Formula:
    label: str  # in reports/main.tex
    lines: tuple[str, ...]  # together, in this order, the equation of the report

    @property
    def tex(self) -> str:
        return aligned(self.lines)


def aligned(lines: tuple[str, ...]) -> str:
    """Several lines under each other, aligned on their ``&`` or on the left."""
    if len(lines) == 1:
        return lines[0].replace("&", "")
    rows = [line if "&" in line else "&" + line for line in lines]
    return r"\begin{aligned}" + r"\\[4pt] ".join(rows) + r"\end{aligned}"


VOLATILITY = Formula(
    "eq:vol",
    (
        r"\hat\sigma_{i,t}=\max\bigl\{&\sqrt5\,\varsigma_{i,t+1},\;\tfrac12\sqrt5\,\mathrm{med}_{i,t},",
        r"&1\%/\sqrt{52}\bigr\}",
    ),
)
IC = Formula(
    "eq:ic",
    (
        r"\mathrm{IC}^{\mathrm{raw}}_{k,t}&=\frac{\sum_j\sum_{i\in U_k}Z^k_{i,j}\,\tilde "
        r"R_{i,j}}{\sum_j\sum_{i\in U_k}(Z^k_{i,j})^2}",
        r"\mathrm{IC}_{k,t}&=\max\Bigl\{0,\;\frac{n_t\,\mathrm{IC}^{\mathrm{raw}}_{k,t}+520\,\overline{\mathrm{IC}}_t}{n_t+520}\Bigr\}",
        r"\overline{\mathrm{IC}}_t&=\frac15\sum_{k'=1}^{5}\mathrm{IC}^{\mathrm{raw}}_{k',t}",
    ),
)
ALPHA = Formula(
    "eq:alpha",
    (r"\alpha_{i,t}=\vartheta\,\hat\sigma_{i,t}\sum_{k=1}^{5}q_{k,t}\,\mathrm{IC}_{k,t}\,Z^k_{i,t}",),
)
FHS = Formula(
    "eq:fhs",
    (
        r"r^{(j)}_i&=\varsigma^{(j)}_i\,e_{i,d+j-1}",
        r"\bigl(\varsigma^{(j+1)}_i\bigr)^2&=\phi\bigl(\varsigma^{(j)}_i\bigr)^2+(1-\phi)\bigl(r^{(j)}_i\bigr)^2",
    ),
)
KERNEL = Formula(
    "eq:kernel",
    (r"\psi_d\propto\exp\!\Bigl(-\frac{(\chi_{d-1}-\chi_t)^2}{2b^2}\Bigr)\,2^{-(t-d)/\tau}",),
)
AFTER = Formula(  # the fund one week later, before any new trade
    "eq:V",
    (
        r"V_s=1&+r_s^\top(x^+-x^-)",
        r"&-c^\top(u^++u^-)-f^\top x^-",
        r"G_s=B^+&[(1+r_s)\circ x^+]",
        r"&+B^-[(1+r_s)\circ x^-]-V_s\mathbf{1}_{\sigma_s}",
    ),
)
TODAY = Formula(
    "eq:today",
    (
        r"x^+-x^-&=x_0+u^+-u^-",
        r"B^+x^++B^-x^-&\le\mathbf{1}+\zeta_0",
        r"x^++x^-&\le\bar x",
        r"u^++u^-&\le\bar v",
    ),
)
HEDGING = Formula(
    "eq:ph",
    (
        r"X^{\nu+1}_s\in\arg\min_{X\in\mathcal X_s}\;&f_s(X)+(\pi^\nu_s)^\top X",
        r"&+\frac{\rho^\nu}{2}\bigl\|X-\hat X^\nu_s\bigr\|^2",
    ),
)
HEDGING_STOP = Formula(
    "eq:phstop",
    (
        r"\frac{\mathbb{E}\|X^{\nu+1}_s-\hat X^\nu_s\|^2}{\max\{1,\,\mathbb{E}\|\hat X^\nu_s\|^2\}}\le "
        r"10^{-10}",
        r"\rho_{\text{ref}}=\frac{\max\{1,\;0.2\,|\mathbb{E}f_s(X^0_s)|\}}{\max\{1,\;\mathbb{E}\|X^0_s-\hat "
        r"X^0_s\|^2\}}",
    ),
)
SHARED = (VOLATILITY, IC, ALPHA, FHS, KERNEL, AFTER, TODAY, HEDGING, HEDGING_STOP)
