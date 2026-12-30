"""B1, B2 and B3: the three points of comparison (report, Section 4.1)."""

from __future__ import annotations

from .card import Card, Code, Judged, Objective, Reading, Setting, Solved, Stages, Theory, Twin

TODAY = Reading(
    "", "**Today's constraints**, common to all the models: see *What all the models share* above."
)
SHARE = "share of NAV"

B1 = Card(
    sentence=(
        "Give each of the five trading rules the same risk, add them up, scale the sum to a volatility of "
        "10% per year, and cut whatever the limits do not allow."
    ),
    stages=Stages(
        known_today=(
            "The scores of the five sleeves, the volatilities and correlations of the 30 instruments, the "
            "book held, the limits. The forecast α is not used."
        ),
        decided_today="The new book, by four steps of arithmetic. Nothing is optimized.",
        seen_later="The returns of the week.",
        decided_later=(
            "Nothing is planned. If a limit is then broken, the rule of next week shrinks the book."
        ),
    ),
    symbols=(
        ("$Z^k_i$", "score of instrument $i$ in sleeve $k$", "−2 to 2"),
        ("$\\hat\\sigma_i$", "volatility forecast of instrument $i$", "return per week"),
        ("$C$", "correlation matrix of the 30 instruments", "−1 to 1"),
        (
            "$\\hat\\Sigma$",
            "covariance matrix: $\\mathrm{diag}(\\hat\\sigma)\\,C\\,\\mathrm{diag}(\\hat\\sigma)$",
            "per week",
        ),
        ("$h^k$, $h$", "book of sleeve $k$ alone at 10% volatility; the sum of the five", SHARE),
        ("$x_0$, $x$", "book held before the decision; book chosen", SHARE),
        ("$\\bar x$, $\\bar v$", "largest position and largest trade allowed", SHARE),
        ("$\\mathrm{use}(x)$", "share used of the most used limit; above 1, a limit is broken", "share"),
    ),
    objective=Objective(
        label="eq:b1",
        before=(
            "There is no objective: nothing is minimized. Each sleeve is first turned into a book with a "
            "volatility of 10% per year, so that a calm instrument gets a larger position than a nervous "
            "one:\n\n"
            "$$h^k_i=\\frac{0.10\\,Z^k_i}{\\sqrt{52}\\,\\hat\\sigma_i\\sqrt{(Z^k)^\\top "
            "C\\,Z^k}}$$\n\n"
            "With their sum $h=\\sum_k h^k$, the book follows in four steps:"
        ),
        lines=(
            r"x^{(1)}&=\frac{0.10/\sqrt{52}}{\sqrt{h^\top\hat\Sigma_th}}\,h",
            r"x^{(2)}&=[x^{(1)}]_{\pm\bar x}",
            r"x^{(3)}&=\frac{x^{(2)}}{\max\{1,\,\mathrm{use}(x^{(2)})\}}",
            r"x&=x_0+[x^{(3)}-x_0]_{\pm\bar v}",
        ),
        terms=(
            Reading("x^{(1)}", "Scale the sum of the five sleeves to a volatility of 10% per year."),
            Reading("x^{(2)}", "Cut every position that is larger than its cap $\\bar x$."),
            Reading("x^{(3)}", "If a limit is still broken, shrink the whole book by the same factor."),
            Reading("x", "Trade toward this book, each instrument by at most its trade cap $\\bar v$."),
        ),
    ),
    constraints=(
        Reading("", "**Largest position** of each instrument: step 2."),
        Reading("", "**The 24 limits**: step 3. The most used limit alone sets the size of the whole book."),
        Reading(
            "",
            "**Largest trade** of each instrument: step 4. It comes last, so a book that must shrink "
            "quickly can stay above a limit for a week.",
        ),
    ),
    scenarios=(
        "None. The rule sees next week only through a covariance matrix: how much each instrument moves, "
        "and which ones move together."
    ),
    solved=Solved(
        kind="A closed formula: no optimization problem",
        solver="none",
        point=(
            "The order of the steps matters. Shrinking the whole book by one factor keeps the mix of the "
            "sleeves; cutting single positions does not."
        ),
    ),
    settings=(
        Setting(
            "volatility target",
            "none",
            "10% per year",
            "Fixed in advance, as for each sleeve alone; not tuned.",
        ),
    ),
    decision=(
        "The rule spreads the book over many instruments, in small positions. Look at the most used limit: "
        "it alone decides the size of the book."
    ),
    found=(
        "The rule cannot hold its 10% target. The limits, mostly the one on capital, cut its book in "
        "«cut_weeks» of «weeks» validation weeks, by a factor of «cut_mean» on average, and it ran at a "
        "volatility of «vol_v». Its costs were «costs_v» bp of the mean NAV per year, against a gross gain "
        "of «gross_v» bp. It starts «above_t» of the test weeks above a limit, since its book sits right "
        "at one, but only «far_t» of them by more than 5%."
    ),
    judged=Judged(
        strengths=(
            "Transparent: each position can be recomputed by hand.",
            "It does not depend on the size of the forecast, only on its direction by sleeve.",
            "Spread over many instruments, so no single forecast decides the result.",
        ),
        weaknesses=(
            "It ignores trading costs when it decides, and it trades a weak sleeve as much as a strong one.",
            "It keeps no margin for next week: the book is as large as a limit allows today.",
        ),
        twins=(
            Twin("B3", "What a forecast, a cost term and an optimizer add to the same five trading rules."),
        ),
    ),
    theory=Theory(
        text=(
            "Risk parity asks that each part of a portfolio carries the same risk, instead of the same "
            "money [@Maillard2010]. Here the parts are the five sleeves: each one has the same volatility "
            "when it is held alone. Their correlations enter only through the last scaling, so the "
            "*contributions* to the risk of the sum are not exactly equal. Dividing each position by the "
            "volatility of its instrument keeps the risk stable when markets become nervous: positions "
            "fall when volatility rises."
        ),
        code=(
            Code("the four steps", "src/spmm/baselines.py", "b1"),
            Code("the book of each sleeve", "src/spmm/sleeves/common.py", "sleeve_holdings"),
        ),
    ),
)

B2 = Card(
    sentence="Choose the book as if next week were certain to be the average week.",
    stages=Stages(
        known_today=(
            "The book held, the limits, the costs, the forecast α and the average volatility multiplier."
        ),
        decided_today="The buys and sells, and so the new book.",
        seen_later=(
            "One week only, the average of the scenarios: each instrument returns exactly its forecast."
        ),
        decided_later="The forced trades of that average week. They are almost never needed.",
    ),
    symbols=(
        ("$u^+$, $u^-$", "today's buys and sells", SHARE),
        ("$x^+$, $x^-$", "long and short positions after today's trades", SHARE),
        ("$\\alpha_t$", "forecast: expected excess return of each instrument", "return per week"),
        (
            "$c$, $f$",
            "cost per unit traded; weekly fee per unit held short",
            "share of the trade, of the position",
        ),
        ("$\\bar\\sigma$", "average volatility multiplier of the scenarios", "1 = volatility unchanged"),
        ("$v^+$, $v^-$", "forced buys and sells after the average week", SHARE),
        (
            "$\\zeta_0$, $\\zeta$",
            "part of each limit still broken today, and after the week",
            "share of the limit",
        ),
        ("$M_0$, $M$", "penalties on them", "«M0» and «M»"),
    ),
    objective=Objective(
        label="eq:b2",
        lines=(
            r"\min\;&c^\top(u^++u^-)+f^\top x^-",
            r"&-\alpha_t^\top(x^+-x^-)",
            r"&+\bar\sigma\,c^\top(v^++v^-)",
            r"&+M\mathbf{1}^\top\zeta+M_0\mathbf{1}^\top\zeta_0",
        ),
        terms=(
            Reading(r"c^\top(u^++u^-)", "Cost of today's trades."),
            Reading(r"f^\top x^-", "Fee on short ETF positions for one week."),
            Reading(
                r"-\alpha_t^\top(x^+-x^-)", "Minus the expected gain: a larger gain lowers the objective."
            ),
            Reading(r"\bar\sigma\,c^\top(v^++v^-)", "Cost of the forced trades of the average week."),
            Reading(r"M\mathbf{1}^\top\zeta", "Penalty on a limit that stays broken after that week."),
            Reading(r"M_0\mathbf{1}^\top\zeta_0", "Large penalty on a limit that stays broken today."),
        ),
    ),
    constraints=(
        TODAY,
        Reading(
            "",
            "**The constraints of next week**, those of the two-stage model (see the card of SP), written "
            "once: for the single scenario $(\\alpha_t,\\bar\\sigma)$.",
        ),
    ),
    scenarios=(
        "One: the mean of the «n» scenarios drawn for the week. The sample is shifted so that its mean "
        "return is exactly the forecast $\\alpha_t$ (*mean-matched*). The spread of the scenarios is lost."
    ),
    solved=Solved(
        kind="Linear program (LP)",
        solver="HiGHS, dual simplex",
        variables=289,
        constraints=199,
        point=(
            "An LP has an optimal solution at a corner of its feasible set. So the model puts the most it "
            "can into the instruments with the highest gain per unit of limit used, until a cap or a limit "
            "stops it: a few large positions, and nothing in between."
        ),
    ),
    settings=(
        Setting(
            "scenarios behind the mean, $N$",
            "100 to 2,000",
            "«n»",
            "Taken from the sample-size study of the two-stage model. With a mean-matched sample, $N$ only "
            "acts on the average volatility multiplier.",
        ),
    ),
    decision=(
        "A few large positions, mostly in Treasury futures, whose risk weight is small. Compare them with "
        "the book of SP on the same date: they are almost the same."
    ),
    found=(
        "B2 and SP chose almost the same books: their weekly returns have a correlation of «corr» in "
        "validation. B2 sat at a limit in «at_limit_v» of the validation weeks and started «above_v» of "
        "them above one, since it keeps no margin. It lost up to «dd_v» of its peak value. In the test it "
        "earned «ret_t» per year, less than cash («cash_t»)."
    ),
    judged=Judged(
        strengths=(
            "Very small and fast: the same model as SP with one scenario instead of «n».",
            "It takes costs, limits and liquidity into account exactly as SP does.",
        ),
        weaknesses=(
            "It is blind to the spread of the outcomes, so it never keeps a margin for a bad week.",
            "It goes to the corners: a small change of the forecast can move a large position.",
        ),
        twins=(
            Twin(
                "SP",
                "The value of the stochastic solution (VSS), seen in a backtest: same model, same "
                "forecast, one scenario against many.",
            ),
        ),
    ),
    theory=Theory(
        text=(
            "Replacing the random vector $\\xi$ by its mean $\\bar\\xi$ gives the *expected value "
            "problem*, $\\min_x z(x,\\bar\\xi)$, with solution $\\bar x$. Its optimal value says little, "
            "because the world will not be average. What counts is the *expected result* of using $\\bar "
            "x$, $\\mathrm{EEV}=\\mathbb{E}[z(\\bar x,\\xi)]$: the cost of its book over all the "
            "scenarios. It is never below the optimum RP of the stochastic program, and the difference is "
            "the VSS [@Birge2011, chapter 4]. Without recourse that can absorb any breach, EEV could even "
            "be infinite; here the slack $\\zeta$ rules this out."
        ),
        code=(
            Code("the model with one scenario", "src/spmm/models/twostage.py", "mean_value"),
            Code("the weekly method", "src/spmm/methods.py", "B2"),
        ),
    ),
)

B3 = Card(
    sentence=(
        "Weigh the expected gain of the book against its variance, as Markowitz did in 1952, with trading "
        "costs and limits added."
    ),
    stages=Stages(
        known_today="The book held, the limits, the costs, the forecast α and the covariance matrix Σ̂.",
        decided_today="The buys and sells, and so the new book.",
        seen_later="Nothing in the model: next week appears only through its mean and its variance.",
        decided_later="Nothing. The model has one stage and plans no forced trade.",
    ),
    symbols=(
        ("$u^+$, $u^-$", "today's buys and sells", SHARE),
        ("$x=x^+-x^-$", "the new book", SHARE),
        ("$\\alpha_t$", "forecast: expected excess return of each instrument", "return per week"),
        ("$\\hat\\Sigma_t$", "covariance matrix of the weekly returns", "per week"),
        ("$\\lambda_{mv}$", "dislike of risk; a larger value gives a smaller book", "no unit"),
        (
            "$c$, $f$",
            "cost per unit traded; weekly fee per unit held short",
            "share of the trade, of the position",
        ),
        ("$\\zeta_0$, $M_0$", "part of each limit still broken today, and its penalty", "share; «M0»"),
    ),
    objective=Objective(
        label="eq:b3",
        lines=(
            r"\min\;&c^\top(u^++u^-)+f^\top x^-",
            r"&-\alpha_t^\top x+\frac{\lambda_{mv}}{2}\,x^\top\hat\Sigma_t\,x",
            r"&+M_0\mathbf{1}^\top\zeta_0",
        ),
        terms=(
            Reading(r"c^\top(u^++u^-)+f^\top x^-", "Cost of today's trades and fee on short positions."),
            Reading(r"-\alpha_t^\top x", "Minus the expected gain."),
            Reading(
                r"\frac{\lambda_{mv}}{2}x^\top\hat\Sigma_tx",
                "The price of risk: half of $\\lambda_{mv}$ times the variance of the weekly return.",
            ),
            Reading(r"M_0\mathbf{1}^\top\zeta_0", "Large penalty on a limit that stays broken today."),
        ),
    ),
    constraints=(
        TODAY,
        Reading(r"x=x^+-x^-", "The net book, which carries the risk. Nothing is asked of next week."),
    ),
    scenarios=(
        "None. Next week is summed up by a mean and a covariance matrix, which is exact only if gains and "
        "losses are judged by their variance alone."
    ),
    solved=Solved(
        kind="Convex quadratic program (QP)",
        solver="Clarabel, interior point",
        variables=144,
        constraints=114,
        point=(
            "The correlation matrix is shrunk toward the identity, so $\\hat\\Sigma_t$ is positive "
            "definite and the optimal book is unique. It moves smoothly with the forecast, while the book "
            "of a linear program jumps from corner to corner."
        ),
    ),
    settings=(
        Setting(
            "dislike of risk, $\\lambda_{mv}$",
            "2, 5, 10, 20, 50",
            "«lam_mv»",
            "Highest score S on the validation years. It is at the edge of the list, so a longer list "
            "might have given another value; the list was fixed in advance.",
        ),
    ),
    decision=(
        "More instruments than in the books of B2 and SP, with positions that balance each other. Look at "
        "the variance term: on nearly every date it stops the book before the limits do."
    ),
    found=(
        "The only method that earned more than cash in validation: «ret_v» per year, against «cash_v». In "
        "the test it came second with «ret_t» (cash: «cash_t»). It starts only «above_v» of the validation "
        "weeks and «above_t» of the test weeks above a limit: a covariance matrix is enough to keep a "
        "margin for a bad week. Its Sharpe ratios, «sharpe_v» and «sharpe_t», are too small to be told "
        "apart from zero on seven years of data."
    ),
    judged=Judged(
        strengths=(
            "It sees risk, and one matrix sums it up. It solves in a few milliseconds.",
            "A unique book that changes little from week to week: the lowest turnover after SP-CVaR.",
        ),
        weaknesses=(
            "Variance treats a gain like a loss of the same size.",
            "It plans no forced trade, and $\\lambda_{mv}$ has no meaning that a risk manager could set "
            "directly.",
        ),
        twins=(
            Twin("SP-CVaR", "Whether scenarios and recourse add something to a covariance matrix."),
            Twin("CC", "Two ways to keep a margin: a penalty on the variance, or a cap on a probability."),
        ),
    ),
    theory=Theory(
        text=(
            "@Markowitz1952 proposed to judge a portfolio by the mean and the variance of its return; "
            "@Kolm2014 review sixty years of practice. The objective is convex, so a point that satisfies "
            "the first-order conditions is optimal. Without limits and costs they read "
            "$\\lambda_{mv}\\hat\\Sigma_t x=\\alpha_t$, "
            "hence\n\n"
            "$$x=\\frac{1}{\\lambda_{mv}}\\,\\hat\\Sigma_t^{-1}\\alpha_t .$$\n\n"
            "Two consequences: "
            "doubling $\\lambda_{mv}$ halves the book, and an error in $\\alpha_t$ passes straight into "
            "the positions, amplified where $\\hat\\Sigma_t$ says that two instruments are close "
            "substitutes."
        ),
        code=(
            Code("the quadratic program", "src/spmm/models/meanvar.py", "solve"),
            Code("the covariance matrix", "src/spmm/risk.py", "ledoit_wolf_correlation"),
        ),
    ),
)
