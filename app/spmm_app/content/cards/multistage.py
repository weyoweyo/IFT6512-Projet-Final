"""SP-MS: a plan over several weeks guides the two-stage model (report, Section 4.4)."""

from __future__ import annotations

from .card import Card, Code, Judged, Objective, Reading, Setting, Solved, Stages, Theory, Twin

WEALTH = "multiple of today's wealth"

SP_MS = Card(
    sentence=(
        "First plan several weeks ahead how much money each trading rule deserves; then build this week's "
        "book with that advice."
    ),
    stages=Stages(
        known_today=(
            "The forecast and the cost of each sleeve run alone, the money it holds now, the market state "
            "(calm or stress) and a tree of possible weeks."
        ),
        decided_today=(
            "The money given to each of the five sleeves and to cash. Then, in a second model, the book of "
            "the 30 instruments."
        ),
        seen_later=(
            "The return of each sleeve and the market state, one week after the other: one branch of the "
            "tree at a time."
        ),
        decided_later=(
            "At each node of the tree, a new allocation, using only what is known there. These later "
            "decisions are a plan: next week the tree is built again."
        ),
    ),
    symbols=(
        ("$l$, $\\mathrm{pa}(l)$, $p_l$", "node of the tree; the node before it; its probability", "–"),
        ("$\\mathcal N$, $\\mathcal N_H$", "all nodes; the nodes of the last week", "–"),
        ("$w_{k,l}$", "money in sleeve $k$ at node $l$, for $k=1,\\dots,5$", WEALTH),
        ("$w_{0,l}$", "cash at node $l$; it may be negative, because sleeves hold futures", WEALTH),
        ("$y^+_{k,l}$, $y^-_{k,l}$", "money moved into and out of sleeve $k$", WEALTH),
        ("$W_l$, $W_0$", "total wealth at node $l$; today", "today = 1"),
        ("$R_{k,l}$, $R_0$", "return of sleeve $k$ in the week before node $l$; of cash", "return per week"),
        ("$\\kappa_k$", "cost of moving one unit of money into or out of sleeve $k$", "share"),
        ("$\\gamma_k$", "risk-weighted exposure of one unit of money in sleeve $k$", "leverage"),
        (
            "$\\eta$, $z_l$, $\\beta$",
            "loss threshold; loss above it at a last node; level of the CVaR",
            "«beta»",
        ),
        ("$\\lambda_{ms}$, $H$", "weight of the CVaR; number of weeks", "«lam_ms»; «H» weeks"),
    ),
    objective=Objective(
        label="eq:ms",
        lines=(
            r"\min\;&\sum_{l\in\mathcal N_H}p_l\,(W_0-W_l)",
            r"&+\lambda_{ms}\Bigl[\eta+\frac{1}{1-\beta}\sum_{l\in\mathcal N_H}p_lz_l\Bigr]",
        ),
        terms=(
            Reading(
                r"\sum_{l\in\mathcal N_H}p_l\,(W_0-W_l)",
                "Expected loss after $H$ weeks: only the end of each path counts.",
            ),
            Reading(
                r"\lambda_{ms}\Bigl[\eta+\frac{1}{1-\beta}\sum_{l\in\mathcal N_H}p_lz_l\Bigr]",
                "$\\lambda_{ms}$ times the CVaR of that loss: the average loss over the worst 5% of the "
                "paths.",
            ),
        ),
    ),
    constraints=(
        Reading(
            r"w_{k,l}=(1+R_{k,l})\,w_{k,\mathrm{pa}(l)}+y^+_{k,l}-y^-_{k,l}",
            "The money in a sleeve grows with its return; then some is added or taken out.",
        ),
        Reading(
            r"\begin{aligned}w_{0,l}=(1&+R_0)\,w_{0,\mathrm{pa}(l)}\\"
            r"&-\sum_{k=1}^5\bigl[(1+\kappa_k)y^+_{k,l}-(1-\kappa_k)y^-_{k,l}\bigr]\end{aligned}",
            "Cash earns the bill rate and pays for every move, with its cost $\\kappa_k$.",
        ),
        Reading(
            r"\sum_{k=1}^5\gamma_kw_{k,l}\le 4\,W_l\quad(l\in\mathcal N)",
            "Risk-weighted leverage of at most 4, at every node.",
        ),
        Reading(r"z_l\ge W_0-W_l-\eta", "The loss above the threshold at a last node…"),
        Reading(r"z_l\ge0\quad(l\in\mathcal N_H)", "…or zero. Together they give the CVaR, as in SP-CVaR."),
        Reading(
            "",
            "**Non-anticipativity.** There is one decision per node, not one per path. Two paths that "
            "share a node share its decision, so the plan cannot use what is not yet known.",
        ),
    ),
    scenarios=(
        "A **tree** instead of a list: a week with several possible outcomes, then again several outcomes "
        "after each of them. Two market states, calm and stress (VIX of 25 or more), follow a Markov chain "
        "estimated on past weeks. At each stage and for each state, one set of outcomes is drawn from past "
        "weeks that led to calm and past weeks that led to stress, so the stress branch is never missing. "
        "Each set is shifted so that its mean is the forecast of each sleeve, and drawn again if some mix "
        "of sleeves could never lose (an *arbitrage*). The tree of $H$ = «H» weeks has 500 paths and 656 "
        "nodes. The second model, SP-CVaR, uses its own «n» scenarios of the 30 instruments."
    ),
    solved=Solved(
        kind="Two linear programs, one after the other: the tree, then SP-CVaR",
        solver="HiGHS, dual simplex (the tree in extensive form)",
        variables=10997,
        constraints=5092,
        point=(
            "The size counted here is that of the tree; the second program has the size of SP-CVaR. A tree "
            "grows exponentially with the number of weeks, so the study fixes the number of paths at about "
            "500 and gives a longer tree fewer outcomes per node: 4 or 5 for $H=4$, against 512 for $H=1$. "
            "Two decomposition methods, progressive hedging and SDDP, are tested against this linear "
            "program on the page *Solving the tree*."
        ),
    ),
    settings=(
        Setting(
            "weeks, $H$",
            "1, 2, 3, 4",
            "«H»",
            "Chosen together with $\\lambda_{ms}$: highest score S when the tree model is run alone on "
            "validation. With each of «other_draws» other draws of the trees, $H=3$ had a higher score.",
        ),
        Setting(
            "weight of the CVaR, $\\lambda_{ms}$",
            "0, 0.01, 0.02, 0.05",
            "«lam_ms»",
            "See $H$. The volatility must be at least half that of an equal mix of the sleeves.",
        ),
        Setting(
            "weight of the CVaR in SP-CVaR, $\\lambda$",
            "0 to 0.2",
            "«lam»",
            "The value chosen for SP-CVaR; not tuned again.",
        ),
    ),
    decision=(
        "Two steps are shown: the money that the tree gives to each sleeve and the leverage that it allows, "
        "then the book. On each of these 24 dates the tree invests something. In the test years it often "
        "holds only cash: the leverage cap is then «tree_cap_floor», and the book is almost closed."
    ),
    found=(
        "Planning several weeks ahead did not clearly help. SP-MS earned «ret_v» per year in validation "
        "and «ret_t» in the test, against «ret_v_SPCVAR» and «ret_t_SPCVAR» for SP-CVaR, with more risk "
        "and higher costs; over «draws» draws of the random numbers it earned more than SP-CVaR in "
        "«ms_more» and less in «ms_less». In «cash_tree_t» of the test weeks, the first of them in "
        "«cash_tree_from», the tree advised to hold cash only. The first decision is not stable: on "
        "«mixed_dates» of 12 dates, some of the «trees» trees hold only cash while others ask for a "
        "leverage of up to «tree_leverage». Run alone, the tree model expected to gain «ms_expected» bp "
        "per week over cash and lost «ms_lost» bp: it sees the cost of moving money between the sleeves, "
        "but not the trading costs inside them, which explain «ms_costs» bp of the difference."
    ),
    judged=Judged(
        strengths=(
            "It can wait: a cost paid once is spread over several weeks, and later decisions can react to "
            "what happens.",
            "The advice is easy to read: which trading rules, and how much risk in total.",
        ),
        weaknesses=(
            "A thin tree, with 4 or 5 outcomes per node, can make a mix of sleeves look almost safe.",
            "The result depends on the random draw more than for any other method.",
            "The costs inside the sleeves are missing from the plan.",
        ),
        twins=(
            Twin(
                "SP-CVaR",
                "The value of planning over several weeks: the same model without the advice of the tree.",
            ),
        ),
    ),
    theory=Theory(
        text=(
            "A **multistage** stochastic program is a sequence of decisions, each one taken with the "
            "information of its date [@Birge2011, section 3.4]. It can be written in two ways: with one "
            "copy of the decisions per *path*, and constraints that force equal decisions where the paths "
            "still look the same; or with one decision per *node*, as here, where these constraints hold "
            "by themselves. The first form is the one that progressive hedging uses. A well-known early "
            "use is the plan of a Japanese insurance company for its assets and liabilities "
            "[@Carino1994].\n\n"
            "How the tree is drawn matters as much as the model. The shift of the means "
            "follows the moment matching of @Hoyland2001, and the test for arbitrage the advice of "
            "@Klaassen2002. A tree is good when another one, built with other random numbers, gives the "
            "same first decision [@Keutchayan2017].\n\n"
            "**From the tree to the book.** Let $a_k$ be the "
            "share of wealth given to sleeve $k$ at the root and $\\bar a$ the mean of the five. SP-CVaR "
            "is then solved with two changes: the forecast uses the weights $q_{k,t}=a_k/\\bar a$, and the "
            "leverage cap is $\\min\\{4,\\max(\\sum_k\\gamma_ka_k,\\,0.05)\\}$. The weights say which "
            "sleeves to prefer; the cap says how much risk to take.\n\n"
            "Only the decision of today is ever "
            "used: next week the tree is built again from new data (*rolling horizon*). The CVaR of the "
            "final loss is judged from today, so the plan made for a later node need not be the one that "
            "would be chosen on arriving there: it is not *time-consistent* [@Shapiro2021]. A nested risk "
            "measure would repair this."
        ),
        code=(
            Code("the tree", "src/spmm/models/tree.py", "build_tree"),
            Code("the linear program on the tree", "src/spmm/models/multistage.py", "extensive_form"),
            Code("from the root to the weights and the cap", "src/spmm/models/multistage.py", "root_mapping"),
            Code("the weekly method", "src/spmm/methods.py", "SPMS"),
        ),
    ),
)
