"""The card of SP-MS and the parts of every card."""

TEXTS = {
    "In one sentence": "一句话",
    "Stages and information": "阶段与信息",
    "Symbols": "符号",
    "Objective": "目标函数",
    "Constraints": "约束",
    "scenarios": "情景",
    "How it is solved": "怎样求解",
    "Settings": "参数",
    "A real decision": "一个真实的决策",
    "Strengths, weaknesses and twin": "优点、缺点和对照方法",
    "Theory and code": "理论与代码",
    "multiple of today's wealth": "今天财富的倍数",
    "First plan several weeks ahead how much money each trading rule deserves; then build this week's book with that advice.": "先往前看几周，决定每条交易规则该分到多少钱；再按这个建议选出本周的持仓。",
    "The forecast and the cost of each sleeve run alone, the money it holds now, the market state (calm or stress) and a tree of possible weeks.": "每个 sleeve 单独运行时的预测和成本、它现在占用的钱、市场状态（平静或压力），以及一棵由可能的周组成的树。",
    "The money given to each of the five sleeves and to cash. Then, in a second model, the book of the 30 instruments.": "分给五个 sleeve 和现金的钱。然后在第二个模型里，决定 30 个品种的持仓。",
    "The return of each sleeve and the market state, one week after the other: one branch of the tree at a time.": "每个 sleeve 的收益和市场状态，一周接一周地揭晓：每次沿树走一个分支。",
    "At each node of the tree, a new allocation, using only what is known there. These later decisions are a plan: next week the tree is built again.": "在树的每个节点重新分配，只用在那里已知的信息。这些后续决定只是计划：下周会重新建树。",
    "node of the tree; the node before it; its probability": "树的节点；它的上一个节点；它的概率",
    "all nodes; the nodes of the last week": "所有节点；最后一周的节点",
    r"money in sleeve $k$ at node $l$, for $k=1,\dots,5$": r"节点 $l$ 上分给 sleeve $k$ 的钱，$k=1,\dots,5$",
    "cash at node $l$; it may be negative, because sleeves hold futures": "节点 $l$ 上的现金；可以为负，因为 sleeve 里有期货",
    "money moved into and out of sleeve $k$": "转入和转出 sleeve $k$ 的钱",
    "total wealth at node $l$; today": "节点 $l$ 的总财富；今天的总财富",
    "today = 1": "今天 = 1",
    "return of sleeve $k$ in the week before node $l$; of cash": "到节点 $l$ 为止的一周里，sleeve $k$ 的收益；现金的收益",
    "cost of moving one unit of money into or out of sleeve $k$": "把一单位钱转入或转出 sleeve $k$ 的成本",
    "risk-weighted exposure of one unit of money in sleeve $k$": "sleeve $k$ 里每单位钱对应的风险加权敞口",
    "leverage": "杠杆",
    "loss threshold; loss above it at a last node; level of the CVaR": "亏损的门槛；末端节点上超过门槛的亏损；CVaR 的水平",
    "weight of the CVaR; number of weeks": "CVaR 的权重；周数",
    "«lam_ms»; «H» weeks": "«lam_ms»；«H» 周",
    "Expected loss after $H$ weeks: only the end of each path counts.": "$H$ 周后的预期亏损：只看每条路径的终点。",
    r"$\lambda_{ms}$ times the CVaR of that loss: the average loss over the worst 5% of the paths.": r"$\lambda_{ms}$ 乘以这个亏损的 CVaR，也就是最差 5% 路径的平均亏损。",
    "The money in a sleeve grows with its return; then some is added or taken out.": "sleeve 里的钱先随收益增减，然后转入或转出一部分。",
    r"Cash earns the bill rate and pays for every move, with its cost $\kappa_k$.": r"现金按短期国债利率计息，并支付每次转账的成本 $\kappa_k$。",
    "Risk-weighted leverage of at most 4, at every node.": "每个节点上，风险加权杠杆最多为 4。",
    "The loss above the threshold at a last node…": "末端节点上超过门槛的亏损……",
    "…or zero. Together they give the CVaR, as in SP-CVaR.": "……或者零。两者合起来就是 CVaR，和 SP-CVaR 一样。",
    "**Non-anticipativity.** There is one decision per node, not one per path. Two paths that share a node share its decision, so the plan cannot use what is not yet known.": "**Non-anticipativity（不可预知性）。** 每个节点只有一个决定，而不是每条路径一个。两条路径经过同一个节点，就共用同一个决定，所以计划不可能用到还不知道的信息。",
    "A **tree** instead of a list: a week with several possible outcomes, then again several outcomes after each of them. Two market states, calm and stress (VIX of 25 or more), follow a Markov chain estimated on past weeks. At each stage and for each state, one set of outcomes is drawn from past weeks that led to calm and past weeks that led to stress, so the stress branch is never missing. Each set is shifted so that its mean is the forecast of each sleeve, and drawn again if some mix of sleeves could never lose (an *arbitrage*). The tree of $H$ = «H» weeks has 500 paths and 656 nodes. The second model, SP-CVaR, uses its own «n» scenarios of the 30 instruments.": "用**树**代替列表：一周有几种可能的结果，每种结果之后又有几种。市场有两种状态，平静和压力（VIX 不低于 25），按马尔可夫链转换，转移概率用历史周估计。在每个阶段、每种状态下，分别从“之后变平静”和“之后变压力”的历史周里抽一组结果，所以压力分支永远不会缺席。每组结果都平移过，均值等于各 sleeve 的预测；如果某种 sleeve 组合永远不会亏（即存在*套利*），就重新抽。$H$ = «H» 周的树有 500 条路径、656 个节点。第二个模型 SP-CVaR 使用自己的 «n» 个情景，覆盖 30 个品种。",
    "Two linear programs, one after the other: the tree, then SP-CVaR": "两个线性规划，先解树，再解 SP-CVaR",
    "HiGHS, dual simplex (the tree in extensive form)": "HiGHS，对偶单纯形法（树用 extensive form）",
    "The size counted here is that of the tree; the second program has the size of SP-CVaR. A tree grows exponentially with the number of weeks, so the study fixes the number of paths at about 500 and gives a longer tree fewer outcomes per node: 4 or 5 for $H=4$, against 512 for $H=1$. Two decomposition methods, progressive hedging and SDDP, are tested against this linear program on the page *Solving the tree*.": "这里统计的是树的规模；第二个规划的规模和 SP-CVaR 相同。周数增加时，树按指数增长，所以本研究把路径数固定在 500 左右，树越长，每个节点的结果就越少：$H=4$ 时是 4 或 5 个，$H=1$ 时是 512 个。*求解情景树*页面用这个线性规划检验了两种分解方法：progressive hedging 和 SDDP。",
    "weeks, $H$": "周数，$H$",
    r"Chosen together with $\lambda_{ms}$: highest score S when the tree model is run alone on validation. With each of «other_draws» other draws of the trees, $H=3$ had a higher score.": r"和 $\lambda_{ms}$ 一起选：在验证期单独运行树模型，取分数 S 最高的。换用另外 «other_draws» 次随机抽样的树时，每次都是 $H=3$ 的分数更高。",
    r"weight of the CVaR, $\lambda_{ms}$": r"CVaR 的权重，$\lambda_{ms}$",
    "See $H$. The volatility must be at least half that of an equal mix of the sleeves.": "见 $H$。波动率至少要达到五个 sleeve 等权组合的一半。",
    r"weight of the CVaR in SP-CVaR, $\lambda$": r"SP-CVaR 里 CVaR 的权重，$\lambda$",
    "The value chosen for SP-CVaR; not tuned again.": "沿用为 SP-CVaR 选的值，没有重新调。",
    "Two steps are shown: the money that the tree gives to each sleeve and the leverage that it allows, then the book. On each of these 24 dates the tree invests something. In the test years it often holds only cash: the leverage cap is then «tree_cap_floor», and the book is almost closed.": "图上有两步：先是树分给每个 sleeve 的钱和允许的杠杆，然后是持仓。这 24 个日期里，树每次都会投资一些。但在测试期，它经常只持有现金：这时杠杆上限降到 «tree_cap_floor»，持仓几乎清空。",
    "Planning several weeks ahead did not clearly help. SP-MS earned «ret_v» per year in validation and «ret_t» in the test, against «ret_v_SPCVAR» and «ret_t_SPCVAR» for SP-CVaR, with more risk and higher costs; over «draws» draws of the random numbers it earned more than SP-CVaR in «ms_more» and less in «ms_less». In «cash_tree_t» of the test weeks, the first of them in «cash_tree_from», the tree advised to hold cash only. The first decision is not stable: on «mixed_dates» of 12 dates, some of the «trees» trees hold only cash while others ask for a leverage of up to «tree_leverage». Run alone, the tree model expected to gain «ms_expected» bp per week over cash and lost «ms_lost» bp: it sees the cost of moving money between the sleeves, but not the trading costs inside them, which explain «ms_costs» bp of the difference.": "往前计划几周，并没有带来明显的好处。SP-MS 每年的收益在验证期是 «ret_v»，测试期是 «ret_t»；SP-CVaR 是 «ret_v_SPCVAR» 和 «ret_t_SPCVAR»，而 SP-MS 的风险和成本都更高。在 «draws» 次随机抽样里，它有 «ms_more» 次赚得比 SP-CVaR 多，«ms_less» 次更少。测试期有 «cash_tree_t» 的周，树建议只持有现金，第一次出现在 «cash_tree_from»。第一步决策并不稳定：12 个日期里有 «mixed_dates» 个，«trees» 棵树中一部分只持有现金，另一部分却要求高达 «tree_leverage» 的杠杆。单独运行时，树模型预计每周比现金多赚 «ms_expected» bp，实际却亏了 «ms_lost» bp：它看得到在 sleeve 之间转账的成本，却看不到 sleeve 内部的交易成本，而后者解释了其中 «ms_costs» bp 的差距。",
    "It can wait: a cost paid once is spread over several weeks, and later decisions can react to what happens.": "它可以等待：一次性的成本能摊到几周里，以后的决定也能根据情况调整。",
    "The advice is easy to read: which trading rules, and how much risk in total.": "建议很好读：用哪些交易规则，总共承担多少风险。",
    "A thin tree, with 4 or 5 outcomes per node, can make a mix of sleeves look almost safe.": "树很稀疏，每个节点只有 4 或 5 个结果，某些 sleeve 组合会显得几乎没有风险。",
    "The result depends on the random draw more than for any other method.": "结果受随机抽样的影响，比其他任何方法都大。",
    "The costs inside the sleeves are missing from the plan.": "计划里漏掉了 sleeve 内部的成本。",
    "The value of planning over several weeks: the same model without the advice of the tree.": "往前计划几周值多少：同一个模型，只是没有树的建议。",
    r"""A **multistage** stochastic program is a sequence of decisions, each one taken with the information of its date [@Birge2011, section 3.4]. It can be written in two ways: with one copy of the decisions per *path*, and constraints that force equal decisions where the paths still look the same; or with one decision per *node*, as here, where these constraints hold by themselves. The first form is the one that progressive hedging uses. A well-known early use is the plan of a Japanese insurance company for its assets and liabilities [@Carino1994].

How the tree is drawn matters as much as the model. The shift of the means follows the moment matching of @Hoyland2001, and the test for arbitrage the advice of @Klaassen2002. A tree is good when another one, built with other random numbers, gives the same first decision [@Keutchayan2017].

**From the tree to the book.** Let $a_k$ be the share of wealth given to sleeve $k$ at the root and $\bar a$ the mean of the five. SP-CVaR is then solved with two changes: the forecast uses the weights $q_{k,t}=a_k/\bar a$, and the leverage cap is $\min\{4,\max(\sum_k\gamma_ka_k,\,0.05)\}$. The weights say which sleeves to prefer; the cap says how much risk to take.

Only the decision of today is ever used: next week the tree is built again from new data (*rolling horizon*). The CVaR of the final loss is judged from today, so the plan made for a later node need not be the one that would be chosen on arriving there: it is not *time-consistent* [@Shapiro2021]. A nested risk measure would repair this.""": r"""**多阶段**随机规划是一连串决策，每个决策只用当时已有的信息 [@Birge2011, section 3.4]。它有两种写法：一种是每条*路径*各有一份决策，再用约束要求“目前看起来还一样”的路径做同样的决定；另一种是每个*节点*一个决策，也就是这里的写法，约束自动成立。Progressive hedging 用的是第一种。早期的一个著名应用，是一家日本保险公司的资产负债计划 [@Carino1994]。

树怎么抽，和模型本身一样重要。均值平移的做法来自 @Hoyland2001 的矩匹配，套利检验则采纳了 @Klaassen2002 的建议。一棵树好不好，要看换一组随机数重新建树，第一步决策是否还一样 [@Keutchayan2017]。

**从树到持仓。** 设 $a_k$ 是根节点上分给 sleeve $k$ 的财富比例，$\bar a$ 是五个比例的平均值。求解 SP-CVaR 时改两处：预测使用权重 $q_{k,t}=a_k/\bar a$；杠杆上限改为 $\min\{4,\max(\sum_k\gamma_ka_k,\,0.05)\}$。权重说明偏好哪些 sleeve，上限说明承担多少风险。

真正执行的只有今天的决策：下周会用新数据重新建树（*rolling horizon*）。最终亏损的 CVaR 是从今天的角度评价的，所以现在为后面某个节点做的计划，不一定是真正走到那里时会选的，也就是说它不是*时间一致*的 [@Shapiro2021]。改用嵌套的风险度量可以解决这个问题。""",
    "the linear program on the tree": "树上的线性规划",
    "from the root to the weights and the cap": "从根节点到权重和杠杆上限",
}
