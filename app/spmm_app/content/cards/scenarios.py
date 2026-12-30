"""CC, SP and SP-CVaR: the models that look at many possible next weeks (report, Sections 4.2 and 4.3)."""

from __future__ import annotations

from .card import Card, Code, Judged, Objective, Reading, Setting, Solved, Stages, Theory, Twin

TODAY = Reading(
    "", "**Today's constraints**, common to all the models: see *What all the models share* above."
)
SHARE = "share of NAV"

CC = Card(
    sentence=(
        "Choose the book now so that the probability of breaking any limit next week stays below a small "
        "number ε."
    ),
    stages=Stages(
        known_today="The book held, the limits, the costs, the forecast α and «n_cc» scenarios of next week.",
        decided_today="The buys and sells, and which scenarios the model gives up on.",
        seen_later="The returns of the week and the change of volatility.",
        decided_later=(
            "Nothing is planned. A limit that breaks is repaired by the next decision, at a cost that the "
            "model does not see."
        ),
    ),
    symbols=(
        ("$u^+$, $u^-$, $x^+$, $x^-$", "today's buys and sells; long and short positions after them", SHARE),
        ("$\\bar r$", "mean return over the scenarios; equal to the forecast $\\alpha_t$", "return per week"),
        ("$s$, $p_s$", "scenario; its probability", "$1/N$ each"),
        (
            "$G_s$",
            "for each of the 24 limits, use minus what is allowed after scenario $s$",
            "0 or less: respected",
        ),
        ("$\\delta_s$", "1 if the model gives up on scenario $s$, 0 if all limits must hold in it", "0 or 1"),
        ("$\\varepsilon$", "largest accepted probability that a limit breaks", "«eps» here"),
        ("$\\bar M$", "constant large enough to switch a limit off", "one per scenario and limit"),
        ("$\\zeta_0$, $M_0$", "part of each limit still broken today, and its penalty", "share; «M0»"),
    ),
    objective=Objective(
        label="eq:cc",
        lines=(
            r"\min\;&c^\top(u^++u^-)+f^\top x^-",
            r"&-\bar r^\top(x^+-x^-)+M_0\mathbf{1}^\top\zeta_0",
        ),
        terms=(
            Reading(r"c^\top(u^++u^-)+f^\top x^-", "Cost of today's trades and fee on short positions."),
            Reading(r"-\bar r^\top(x^+-x^-)", "Minus the expected gain."),
            Reading(r"M_0\mathbf{1}^\top\zeta_0", "Large penalty on a limit that stays broken today."),
        ),
    ),
    constraints=(
        TODAY,
        Reading(
            r"G_s\le\bar M\delta_s\mathbf{1}",
            "If $\\delta_s=0$, all 24 limits must hold after scenario $s$. If $\\delta_s=1$, the "
            "right-hand side is so large that the constraint disappears: the model gives up on that "
            "scenario.",
        ),
        Reading(r"\delta_s\in\{0,1\}", "A scenario is kept or given up; there is nothing in between."),
        Reading(
            r"\sum_sp_s\delta_s\le\varepsilon",
            "The scenarios given up have a total probability of at most $\\varepsilon$: with «n_cc» "
            "equally likely scenarios and $\\varepsilon$ = «eps», at most «given_up» of them.",
        ),
    ),
    scenarios=(
        "«n_cc» weeks drawn from the pool of past weeks, with more weight on weeks that began with a "
        "similar VIX, and shifted so that their mean is the forecast. A scenario acts on the limits in two "
        "ways: returns move the positions and the NAV, and a rise in volatility lowers the leverage that "
        "is allowed. After solving, the breach probability of the chosen book is measured on the *whole* "
        "pool, most of which the model never saw."
    ),
    solved=Solved(
        kind="Mixed-integer linear program (MILP), called Form A",
        solver=(
            "HiGHS, branch and bound; it stops within 0.01 bp of NAV of the optimum, or after "
            "«mip_seconds» seconds"
        ),
        variables=644,
        constraints=2233,
        integers=250,
        point=(
            "The search needs a good start and tight constants. The start is the book of **Form B**, a "
            "linear program that asks for a little more than the chance constraint (see *Theory*). Each "
            "$\\bar M$ is computed for its scenario and its limit from the largest book that the caps "
            "allow: with one large constant for all, the relaxation in which $\\delta_s$ may be a fraction "
            "would constrain almost nothing, and the search would be much longer."
        ),
    ),
    settings=(
        Setting(
            "accepted breach probability, $\\varepsilon$",
            "1%, 5%, 10%",
            "«eps»",
            "Two steps. On the 24 dates, a value stays in the list if the breach probability measured on "
            "the whole pool is at most $2\\varepsilon$ on average (all three stayed). Then the highest "
            "score S on the validation years.",
        ),
        Setting(
            "form of the model",
            "A (binary), B (CVaR)",
            "«cc_form»",
            "Form A is exact on the sample; it is kept because its median time on the 24 dates is below 20 "
            "seconds.",
        ),
        Setting(
            "scenarios, $N$",
            "none",
            "«n_cc»",
            "Fixed in advance: with $\\varepsilon=1\\%$, fewer than 100 scenarios would allow none to be "
            "given up.",
        ),
    ),
    decision=(
        "Look at the scenarios in which a limit breaks before any forced trade: the model accepts at most "
        "«given_up» among the scenarios that it saw. The figure shows another sample of the same week, so "
        "it can hold more of them."
    ),
    found=(
        "On the 24 dates, a book chosen without the constraint breaks a limit with a probability of "
        "«plain_calm» on calm dates and «plain_stress» on stress dates; both forms bring it below "
        "$\\varepsilon$ on average, for at most «cc_cost» bp of NAV per week. In validation CC earned "
        "«ret_v» per year against «cash_v» for cash. In the test it had the highest return, «ret_t» per "
        "year (cash: «cash_t»), and a Sharpe ratio of «sharpe_t»; but it earned this in two years, 2020 "
        "(«year_2020») and 2025 («year_2025»), and lost «other_years» over the five others together. After "
        "a correction for the 21 pairs of methods, its lead is not significant. Measured as in the model, "
        "a limit broke in «cc_breach_v» of the validation weeks and «cc_breach_t» of the test weeks, "
        "against a target of «eps»."
    ),
    judged=Judged(
        strengths=(
            "The setting has a plain meaning: a probability that a risk manager can discuss.",
            "It covers all 24 limits together, with the joint behaviour of the 30 instruments.",
            "It keeps a margin for a bad week, so forced sales are rare.",
        ),
        weaknesses=(
            "It counts the breaches and ignores their size: a scenario given up may be a very bad one.",
            "A probability of 1% estimated from «n_cc» scenarios rests on two or three of them.",
            "An integer program: the slowest of the seven, and its time varies from week to week.",
        ),
        twins=(
            Twin("B3", "Two ways to keep a margin: a cap on a probability, or a penalty on the variance."),
            Twin("SP-CVaR", "Counting the bad weeks, or measuring how bad they are."),
        ),
    ),
    theory=Theory(
        text=(
            "A *chance constraint* asks that a condition holds with a given probability [@Charnes1959]. "
            "Here it is a **joint** one [@Birge2011, section 3.2]:\n\n"
            "$$\\mathbb{P}\\bigl[G(x,\\xi)\\le "
            "0\\bigr]\\ge 1-\\varepsilon ,$$\n\n"
            "one probability for the 24 limits together, which is "
            "stricter than the same probability for each limit alone. The set of books that satisfy it is "
            "not convex in general: it is a union, over the ways to choose the scenarios given up, of "
            "convex sets. This is why the sampled form needs binary variables [@Luedtke2008].\n\n"
            "**Form "
            "B** replaces the probability by a conditional value-at-risk [@Nemirovski2007]. Let $Y$ be the "
            "largest entry of $G$. Then\n\n"
            "$$\\mathrm{CVaR}_{1-\\varepsilon}(Y)\\le "
            "0\\;\\Rightarrow\\;\\mathbb{P}[Y>0]\\le\\varepsilon ,$$\n\n"
            "because the CVaR is never below "
            "the VaR. The condition on the left is convex, and on a sample it is a linear program with "
            "6,365 constraints. It asks for more than the chance constraint does, so on the 24 dates its "
            "breach probability is well below that of Form A, for a higher cost (see the page *Stochastic "
            "programming*)."
        ),
        code=(
            Code("both forms", "src/spmm/models/chance.py", "build_model"),
            Code("the constants $\\bar M$", "src/spmm/models/chance.py", "big_m"),
            Code("the breach probability", "src/spmm/models/chance.py", "breach_probability"),
            Code("the weekly method", "src/spmm/methods.py", "CC"),
        ),
    ),
)

FORCED = (
    Reading(
        r"g^+_s-g^-_s=(1+r_s)\circ(x^+-x^-)+v^+_s-v^-_s",
        "Each position moves with its return; then the forced trades are added. This gives the book $g_s$ "
        "of next week.",
    ),
    Reading(
        r"B^+g^+_s+B^-g^-_s\le V_s\mathbf{1}_{\sigma_s}+\zeta_s",
        "The 24 limits of next week, on the new NAV $V_s$. If volatility rises, less leverage is allowed. "
        "What is still too much goes into $\\zeta_s$.",
    ),
    Reading(r"v^+_s+v^-_s\le\bar v", "Forced trades are capped by the liquidity of the market."),
)
TWO_STAGE_SYMBOLS = (
    ("$u^+$, $u^-$, $x^+$, $x^-$", "today's buys and sells; long and short positions after them", SHARE),
    ("$s$, $p_s$", "scenario; its probability", "$1/N$ each"),
    ("$r_s$, $\\sigma_s$", "returns of the week; volatility multiplier", "return; 1 = unchanged"),
    ("$v^+_s$, $v^-_s$", "forced buys and sells after scenario $s$", SHARE),
    ("$g^+_s$, $g^-_s$", "long and short positions after the forced trades", SHARE),
    ("$V_s$", "NAV after the week, before the forced trades", "today = 1"),
    ("$\\ell_s$", "loss of the week, with the cost of the forced trades", SHARE),
    (
        "$\\zeta_0$, $\\zeta_s$",
        "part of each limit still broken today, and after the week",
        "share of the limit",
    ),
    ("$M_0$, $M$", "penalties on them", "«M0» and «M»"),
)
LOSS = (
    "The loss of the week in scenario $s$ holds the cost of the forced trades, which is higher when "
    "markets are nervous ($\\sigma_s>1$):\n\n"
    "$$\\ell_s=1-V_s+\\sigma_s\\,c^\\top(v^+_s+v^-_s)$$"
)
DRAWS = (
    "«n» weeks drawn from the pool of past weeks, with more weight on weeks that began with a similar VIX, "
    "and rescaled to today's volatility. The sample is shifted so that its mean is exactly the forecast "
    "(*mean-matched*): without this, luck in the draw looks like a gain, and the model takes positions for "
    "it."
)

SP = Card(
    sentence=(
        "Choose the book that loses the least on average over many possible next weeks, counting the "
        "trades that each of them would force."
    ),
    stages=Stages(
        known_today="The book held, the limits, the costs, the forecast α and «n» scenarios of next week.",
        decided_today="The buys and sells: one book, the same for all scenarios.",
        seen_later="The returns of the week and the change of volatility: one of the scenarios.",
        decided_later=(
            "The forced trades of that scenario, just enough to bring the book back inside its limits at "
            "the lowest cost."
        ),
    ),
    symbols=TWO_STAGE_SYMBOLS,
    objective=Objective(
        label="eq:ts",
        before=LOSS,
        lines=(
            r"\min\;&\sum_sp_s\bigl[\ell_s+M\mathbf{1}^\top\zeta_s\bigr]",
            r"&+M_0\mathbf{1}^\top\zeta_0",
        ),
        terms=(
            Reading(
                r"\sum_sp_s\,\ell_s",
                "Expected loss: costs of today, minus the expected gain, plus the average cost of the "
                "forced trades.",
            ),
            Reading(
                r"\sum_sp_s\,M\mathbf{1}^\top\zeta_s",
                "Penalty on limits that stay broken after the forced trades: 5 bp of NAV for each 1% of a "
                "limit.",
            ),
            Reading(r"M_0\mathbf{1}^\top\zeta_0", "Large penalty on a limit that stays broken today."),
        ),
    ),
    constraints=(
        TODAY,
        *FORCED,
        Reading(
            "",
            "All of these hold **for every scenario** $s$. Only the book of today is common to them: it "
            "must be chosen before the scenario is known.",
        ),
    ),
    scenarios=DRAWS,
    solved=Solved(
        kind="Linear program (LP): all scenarios written in one problem, the extensive form",
        solver="HiGHS, dual simplex",
        variables=14644,
        constraints=8614,
        point=(
            "Each scenario adds its own block of variables and constraints, and only the 120 variables of "
            "today's book link the blocks. This shape is what the L-shaped method uses to split a large "
            "problem into one small problem per scenario [@Birge2011, section 5.1]. With «n» scenarios the "
            "whole problem solves in less than a second, so no decomposition is needed."
        ),
    ),
    settings=(
        Setting(
            "scenarios, $N$",
            "100, 250, 500, 1,000, 2,000",
            "«n», mean-matched",
            "The smallest $N$ whose book costs at most «gap_bp» bp more than the true optimum of the whole "
            "pool, and that solves in less than «time_s» seconds (24 dates, 20 samples per size).",
        ),
        Setting(
            "weight of the CVaR, $\\lambda$", "none", "0", "By definition: SP looks at the average loss only."
        ),
    ),
    decision=(
        "Compare the book with that of B2 on the same date. Then look at the loss by scenario: the "
        "distribution is wide, but this model sees only its mean."
    ),
    found=(
        "The value of the stochastic solution is almost zero: the median VSS is «vss_median» bp, and it is "
        "above 0.01 bp in only «vss_share» of the weeks. As long as no limit breaks, the loss is a linear "
        "function of the returns, and the average loss is then the loss of the average week, which is what "
        "B2 minimizes. Only forced trades break this equality, and they are cheap. So SP and B2 hold "
        "almost the same books (correlation of the weekly returns «corr»), with a leverage of «lev_v» on "
        "average and falls of «dd_v» and «dd_t» from a peak. Perfect foresight of the week would be worth "
        "«evpi» bp per week: the forecasts know very little."
    ),
    judged=Judged(
        strengths=(
            "It plans what a real fund must do after a bad week, with its cost.",
            "A linear program, fast and exact on its sample; RP, EEV, WS and so VSS and EVPI follow from it.",
        ),
        weaknesses=(
            "It is neutral to risk: two books with the same average loss are equal to it, however wide the "
            "losses of one of them.",
            "It still goes up to its limits: it starts «above_t» of the test weeks above one, «far_t» by "
            "more than 5%.",
        ),
        twins=(
            Twin("B2", "The value of the stochastic solution (VSS), seen in a backtest."),
            Twin("SP-CVaR", "What the dislike of large losses changes: the same model with $\\lambda>0$."),
        ),
    ),
    theory=Theory(
        text=(
            "This is a two-stage stochastic linear program **with recourse** [@Dantzig1955; @Birge2011, "
            "chapter 3]. In general form,\n\n"
            "$$\\begin{aligned}\\min_x\\;&c^\\top "
            "x+\\mathbb{E}\\bigl[Q(x,\\xi)\\bigr]\\\\ Q(x,\\xi)=\\min_{y\\ge 0}\\;&q(\\xi)^\\top y\\\\ "
            "\\text{such that }&Wy=h(\\xi)-T(\\xi)x,\\end{aligned}$$\n\n"
            "where $x$ is decided *here and "
            "now* and $y$, the recourse, after $\\xi$ is seen. The matrix $W$ is the same in every "
            "scenario (*fixed recourse*), and the slack $\\zeta_s$ can absorb any breach, so every book of "
            "today has a feasible recourse (*relatively complete recourse*). With a finite list of "
            "scenarios, $\\mathbb{E}[Q]$ is a sum, and everything becomes one linear program.\n\n"
            "**Three "
            "values** [@Birge2011, chapter 4]. RP is the optimum of this problem. EEV is the average cost "
            "of the book of B2 under the same scenarios. WS, *wait and see*, is the average cost if each "
            "scenario were known before choosing. For a minimization, "
            "$\\mathrm{WS}\\le\\mathrm{RP}\\le\\mathrm{EEV}$ (true in all «weeks» validation weeks), "
            "and\n\n"
            "$$\\begin{aligned}\\mathrm{VSS}&=\\mathrm{EEV}-\\mathrm{RP},\\\\ "
            "\\mathrm{EVPI}&=\\mathrm{RP}-\\mathrm{WS}.\\end{aligned}$$\n\n"
            "**Sampling** (sample average "
            "approximation, SAA). With $N$ sampled scenarios instead of the whole pool, the optimum is too "
            "optimistic on average, $\\mathbb{E}[\\hat v_N]\\le v^*\\le F(\\hat x_N)$, where $F$ is the "
            "true cost of the sampled book [@Mak1999; @Shapiro2021]. The pool is finite, so the study "
            "computes both sides exactly."
        ),
        code=(
            Code("the linear program", "src/spmm/models/twostage.py", "build_model"),
            Code("RP, EEV and WS", "src/spmm/models/twostage.py", "value_of_information"),
            Code("the weekly method", "src/spmm/methods.py", "SP"),
        ),
    ),
)

SP_CVAR = Card(
    sentence=(
        "The two-stage model with a dislike of bad weeks: it also pays for the average loss of the worst "
        "5% of the scenarios."
    ),
    stages=Stages(
        known_today="The same as SP: the book held, the limits, the costs, the forecast α and «n» scenarios.",
        decided_today="The buys and sells, and a loss threshold η.",
        seen_later="The returns of the week and the change of volatility: one of the scenarios.",
        decided_later="The forced trades of that scenario.",
    ),
    symbols=(
        *TWO_STAGE_SYMBOLS,
        ("$\\beta$", "level of the CVaR: it looks at the worst $1-\\beta$ of the scenarios", "«beta»"),
        ("$\\eta$", "loss threshold; at the optimum, the VaR", SHARE),
        ("$z_s$", "part of the loss of scenario $s$ above the threshold", SHARE),
        ("$\\lambda$", "weight of the CVaR against the average loss", "«lam» here"),
    ),
    objective=Objective(
        label="eq:ts",
        before=LOSS,
        lines=(
            r"\min\;&\sum_sp_s\bigl[\ell_s+M\mathbf{1}^\top\zeta_s\bigr]",
            r"&+\lambda\Bigl[\eta+\frac{1}{1-\beta}\sum_sp_sz_s\Bigr]",
            r"&+M_0\mathbf{1}^\top\zeta_0",
        ),
        terms=(
            Reading(
                r"\sum_sp_s\bigl[\ell_s+M\mathbf{1}^\top\zeta_s\bigr]",
                "As in SP: the expected loss and the penalty on limits that stay broken.",
            ),
            Reading(
                r"\eta+\frac{1}{1-\beta}\sum_sp_sz_s",
                "The CVaR of the loss: the threshold, plus the average excess over it in the bad "
                "scenarios. With «n» scenarios and $\\beta$ = «beta», it is the mean loss of the five "
                "worst ones.",
            ),
            Reading(
                r"\lambda", "How many units of average loss the fund would pay to have one unit of CVaR less."
            ),
            Reading(r"M_0\mathbf{1}^\top\zeta_0", "Large penalty on a limit that stays broken today."),
        ),
    ),
    constraints=(
        TODAY,
        *FORCED,
        Reading(r"z_s\ge\ell_s-\eta", "The excess of the loss over the threshold…"),
        Reading(
            r"z_s\ge 0",
            "…or zero if the loss is below it. The minimization makes $z_s$ the larger of the two.",
        ),
    ),
    scenarios=DRAWS + " Here the spread of the scenarios matters, not only their mean.",
    solved=Solved(
        kind="Linear program (LP), in extensive form",
        solver="HiGHS, dual simplex",
        variables=14745,
        constraints=8714,
        point=(
            "Compared with SP, 101 variables ($\\eta$ and the $z_s$) and «n» constraints are enough to "
            "measure the worst weeks: a risk measure defined by a quantile becomes linear. The price is "
            "that the $z_s$ link all the scenarios through $\\eta$, which makes methods that treat each "
            "scenario alone harder to use."
        ),
    ),
    settings=(
        Setting(
            "weight of the CVaR, $\\lambda$",
            "0, 0.02, 0.05, 0.1, 0.2",
            "«lam»",
            "Highest score S on validation among the values whose volatility is at least half that of B1, "
            "so that holding cash cannot be chosen.",
        ),
        Setting("level, $\\beta$", "none", "«beta»", "The usual level for weekly risk; fixed in advance."),
        Setting(
            "scenarios, $N$",
            "100 to 2,000",
            "«n»",
            "From the sample-size study, as for SP. The CVaR then rests on five scenarios, which is a "
            "limit of the study.",
        ),
    ),
    decision=(
        "Look at the two terms against each other: the expected gain, and $\\lambda$ times the CVaR. When "
        "the second is larger, the model keeps its book only because selling costs too. From cash it would "
        "hold nothing on any of the 24 dates."
    ),
    found=(
        "$\\lambda$ does not act like a smooth dial. Volatility falls from «lam_vol_0» per year at "
        "$\\lambda=0$ to «lam_vol_002» at 0.02 and «lam_vol_005» at 0.05, and at 0.1 and above the book is "
        "empty in every week. At the chosen value the model opened a book in 2013 and then mostly let it "
        "shrink: its mean leverage was «lev_2013» in 2013 and «lev_2019» in 2019. It never started a test "
        "week above a limit, but it earned less than cash in both periods: «ret_v» per year against "
        "«cash_v», then «ret_t» against «cash_t». The random draw matters: over five draws of the "
        "scenarios its validation Sharpe ratio goes from «draw_low» to «draw_high»."
    ),
    judged=Judged(
        strengths=(
            "It looks at the losses only, and at their size. The CVaR is coherent: spreading a book never "
            "raises it above the sum of its parts.",
            "Still a linear program.",
            "The scenarios now change the book: with the CVaR term, the VSS is «vss_lam» bp per week.",
        ),
        weaknesses=(
            "$\\lambda$ decides *whether* to open a book, not *how large* it is (see *Theory*).",
            "Five scenarios carry the CVaR, so the result depends on the draw.",
        ),
        twins=(
            Twin("SP", "What the dislike of large losses changes: $\\lambda>0$ against $\\lambda=0$."),
            Twin("B3", "Scenarios and recourse against a covariance matrix."),
            Twin("SP-MS", "The same model with the advice of a plan over several weeks."),
        ),
    ),
    theory=Theory(
        text=(
            "The **VaR** at level $\\beta$ is the loss that is not exceeded with probability $\\beta$. The "
            "**CVaR** is, roughly, the average of the losses beyond it. A quantile is hard to optimize, "
            "but @Rockafellar2000 showed that the CVaR is itself the solution of a small "
            "minimization:\n\n"
            "$$\\begin{aligned}\\mathrm{CVaR}_\\beta(\\ell)=\\min_\\eta\\;&\\eta+\\frac{1}{1-\\beta}\\\\ "
            "&\\times\\mathbb{E}\\bigl[\\max(\\ell-\\eta,0)\\bigr].\\end{aligned}$$\n\n"
            "The "
            "function is convex in $\\eta$ and in the book, its minimum is reached at "
            "$\\eta=\\mathrm{VaR}_\\beta$, and $\\max(\\ell_s-\\eta,0)$ becomes the variable $z_s$ with "
            "two linear constraints.\n\n"
            "**Why the size of the book is all or nothing.** Start from cash "
            "and forget the limits. If the book is doubled, the expected gain, the trading cost and the "
            "CVaR all double: the objective is *positively homogeneous*, $J(2x)=2\\,J(x)$. So if some book "
            "has a negative objective, twice that book is better still, until a limit stops it; if none "
            "has, the optimum is to hold nothing. A variance, which is multiplied by four, would not do "
            "this: that is why B3 holds books of a moderate size. A CVaR *budget*, written as a "
            "constraint, would fix the size directly; it is the first extension proposed in the report."
        ),
        code=(
            Code("the linear program, with the CVaR rows", "src/spmm/models/twostage.py", "build_model"),
            Code("the CVaR of a sample", "src/spmm/scenarios.py", "weighted_cvar"),
            Code("the weekly method", "src/spmm/methods.py", "SP"),
        ),
    ),
)
