"""The study: solving the tree, backtest, measures."""

TEXTS = {
    """
*What would each method have earned if the fund had followed it every week, and how were its settings chosen
without looking at the answer?*
""": "*如果基金每周都照着某种方法做，它会赚多少？参数又是怎样在不偷看答案的情况下选出来的？*",
    "Decision day, at the close": "决策日，收盘时",
    "The method sees prices up to this minute. It gets the book, the forecast, the scenarios and the limits of the day, and answers with a target book.": "方法能看到截至这一刻的价格。它拿到当前持仓、预测、情景和当天的限额，给出一个目标持仓。",
    "Next day, at the close": "第二天，收盘时",
    "The fund trades to the target. It pays spread, fee and market impact on each trade: the full cost, not the constant one of the models.": "基金交易到目标持仓。每笔交易都付价差、手续费和市场冲击。这是全部的真实成本，不是模型里的常数成本。",
    "Every day": "每天",
    "Positions gain or lose, cash earns the bill rate, short positions pay their fee, and futures contracts are renewed when they end.": "仓位有涨有跌，现金按短期国债利率计息，空头付费用，期货合约到期时换月。",
    "Next decision day": "下一个决策日",
    "The book has moved. Its use of the 24 limits is measured with the volatility of the new day. The next decision starts from there.": "持仓已经变了。用新一天的波动率重新计算 24 个限额的使用情况，下一次决策从这里开始。",
    r"""
- **Nothing from the future.** A decision uses data up to its own day; the trade takes place one day later.
- **The same world for all.** The seven methods get the same data, forecasts, limits, costs and starting fund
  of
  \$100 million. The random draws have fixed seeds.
- **Every dollar is counted.** Gains, interest, fees and costs add up to the change of the NAV each day, to
  within a millionth of a dollar. The bridge on the page *Costs and trading* shows it.
- **Costs are always on.**
""": """- **不用未来的信息。** 每次决策只用当天及以前的数据，交易在一天后才成交。
- **对所有方法一视同仁。** 七种方法拿到的数据、预测、限额、成本都一样，起始资金都是 1 亿美元。随机抽样的种子是固定的。
- **每一块钱都算清楚。** 每天的盈亏、利息、费用和成本加起来，等于 NAV 的变化，误差不到百万分之一美元。“成本与交易”页面的瀑布图可以看到这一点。
- **成本始终计入。**""",
    r"""
Validation compares the candidates with one score, made from the weekly returns over cash $e_w$:

$$S=\begin{cases}\bar e\,/\,\mathrm{CVaR}_{95\%}(-e)&\text{if }\bar e\ge0\\[4pt]
\bar e\times\mathrm{CVaR}_{95\%}(-e)&\text{if }\bar e<0\end{cases}$$
""": r"""验证期用同一个分数比较所有候选参数，它由超出现金的周收益 $e_w$ 算出：

$$S=\begin{cases}\bar e\,/\,\mathrm{CVaR}_{95\%}(-e)&\text{if }\bar e\ge0\\[4pt]
\bar e\times\mathrm{CVaR}_{95\%}(-e)&\text{if }\bar e<0\end{cases}$$""",
    """
A gain is divided by the size of the bad weeks, as in a Sharpe ratio. For a loss, a division would reward the
candidate with the larger risk, so the score multiplies instead: a small loss with a small risk scores higher
than a large one.

**A rule against "do nothing".** When most candidates lose, the least bad one is to hold cash. So a candidate
counts only if its volatility is at least half of that of B1 (for the tree alone: of an equal mix of the five
sleeves).
""": """赚钱时，用收益除以坏情况的大小，和 Sharpe 类似。亏钱时如果还用除法，风险越大的候选反而得分越高，所以改用乘法：亏得少、风险小的，得分高于亏得多、风险大的。

**防止“什么都不做”获胜的规则。** 如果大多数候选都亏钱，亏得最少的就是只持有现金。所以，只有波动率至少达到 B1 一半的候选才算数（单独评估情景树时，比较的对象是五个 sleeve 的等权组合）。""",
    r"Weight of past weeks, $b$ and $\tau$": r"历史周的权重，$b$ 和 $\tau$",
    "Smallest error of the 5% VaR forecasts for the book of B1": "对 B1 持仓的 5% VaR 预测误差最小",
    "Number of scenarios, $N$": "情景数量 $N$",
    "Smallest $N$ with a mean loss below «gap_bp» bp against the full pool and a time below «time_s» seconds": "满足两个条件的最小 $N$：和完整情景池相比平均损失低于 «gap_bp» bp，求解时间低于 «time_s» 秒",
    r"CC: allowed probability, $\varepsilon$": r"CC：允许的概率 $\varepsilon$",
    "Highest score $S$": "分数 $S$ 最高",
    r"SP-CVaR: weight of the CVaR, $\lambda$": r"SP-CVaR：CVaR 的权重 $\lambda$",
    r"Highest score $S$ (SP is the same model with $\lambda=0$)": r"分数 $S$ 最高（SP 是同一个模型，取 $\lambda=0$）",
    r"B3: weight of the variance, $\lambda_{mv}$": r"B3：方差的权重 $\lambda_{mv}$",
    r"SP-MS: weeks and weight, $H$ and $\lambda_{ms}$": r"SP-MS：周数和权重，$H$ 和 $\lambda_{ms}$",
    "Highest score $S$ of the tree model alone": "单独运行树模型时，分数 $S$ 最高",
    """
Most of the chosen values lie at the edge of their list, so a longer list might have given another choice. The
lists were fixed in advance and kept: adding values after seeing the winners would only follow the noise
further.
""": "选中的值大多在候选列表的边缘，所以列表再长一些，结果可能就不同了。列表是事先定好的，之后没有再改：看到赢家以后再加新的值，只会更加追着噪声跑。",
    """
**Every try is on record.** A line is written in a log *before* each validation backtest starts, and none is
ever deleted: «choose_runs» backtests to choose the settings and compare the methods, then «draw_runs» more to
measure the luck of the random draws. (The 16 settings of the tree alone were simulated without this log; all
are saved.) The number matters: among «trials» strategies without any skill, the highest Sharpe ratio would be
about «by_luck» by luck alone, and the highest one found was «best» («best_method») [@Bailey2014].
""": "**每次尝试都有记录。** 每个验证期回测在开始*之前*就先写进日志，而且从不删除：选参数和比较方法用了 «choose_runs» 个回测，之后又用 «draw_runs» 个来衡量随机抽样的运气成分。（单独运行树模型的 16 组参数没有写进这个日志，但结果都保存了。）次数很重要：在 «trials» 个毫无能力的策略里，光靠运气，最高的 Sharpe 也会有大约 «by_luck»，而实际找到的最高值是 «best»（«best_method»）[@Bailey2014]。",
    "1. Freeze": "1. 冻结",
    "All settings are saved with the version of the code, a fingerprint of every source file.": "保存所有参数和代码版本，代码版本是每个源文件的指纹。",
    "2. Unlock": "2. 解锁",
    "The program refuses to open the years 2020–2026 unless the settings are frozen and the code is unchanged.": "参数没有冻结，或者代码有改动，程序就拒绝打开 2020–2026 年的数据。",
    "3. Run once": "3. 只跑一次",
    "Each method goes on with the book it held at the end of 2019. A second run is refused.": "每种方法从 2019 年底的持仓接着跑。想再跑第二次会被拒绝。",
    """
**What really happened.** The first attempt stopped on SP-MS because of a programming error: a saved number
was read back as text. The error was fixed without changing any setting, the code was frozen again, and the
test ran to its end; the six other methods gave exactly the same results both times. Later, the whole study
was replayed in a new folder and gave the same numbers. The checks added after the test use validation weeks
only and changed no setting.
""": "**实际发生了什么。** 第一次运行在 SP-MS 上因为一个编程错误停了下来：保存的一个数字被当成文字读了回来。修好这个错误时没有改动任何参数，代码重新冻结，测试完整跑完。其他六种方法两次的结果完全一样。后来整个研究在新文件夹里重跑了一遍，得到同样的数字。测试之后补充的检查只用了验证期的数据，也没有改动任何参数。",
    "Backtest and settings": "回测与参数",
    "One week of the backtest": "回测中的一周",
    "How settings were chosen": "参数是怎样选的",
    "Setting": "参数",
    "Tried": "试过",
    "Chosen": "选中",
    "Rule": "规则",
    "The test, run once": "只跑一次的测试",
    "Reliability: how far to trust the results": "可信度：结果有多可靠",
    "the simulation": "模拟过程",
    "the score and the rule against holding cash": "分数，以及防止只持有现金的规则",
    "the freeze and the test": "冻结与测试",
    """
*What do the numbers of the results mean, and what can they not tell?*

$R_w$ is the return of the fund in week $w$ after all trading costs, $e_w$ the same minus the return of cash,
$n$ the number of weeks, NAV the value of the fund. One **basis point** (bp) is 0.01%.
""": """*结果里的这些数字是什么意思？又有什么是它们说明不了的？*

$R_w$ 是基金在第 $w$ 周扣除全部交易成本后的收益，$e_w$ 是它减去现金收益，$n$ 是周数，NAV 是基金的净值。一个**基点**（bp）是 0.01%。""",
    "**Net return per year.** The constant yearly return that gives the same final value. Compare it with cash, which earned «cash_v» in validation and «cash_t» in the test: a positive return is not yet a success.": "**年化净收益。** 能得到同样最终净值的固定年收益率。要和现金比：现金在验证期每年赚 «cash_v»，测试期每年赚 «cash_t»。收益为正，还不等于成功。",
    "**Volatility.** How much the weekly returns vary, per year. It counts good and bad surprises alike.": "**波动率。** 周收益的变化幅度，年化。意外的好消息和坏消息都算在内。",
    "**Sharpe ratio.** Return over cash per unit of risk, per year. It does not depend on the leverage, so books of different sizes can be compared. It says nothing about rare crashes, and over a few years its error is large.": "**Sharpe。** 每承担一单位风险，比现金多赚多少，年化。它不受杠杆影响，所以大小不同的持仓也能比较。但它反映不了罕见的暴跌，而且只有几年数据时误差很大。",
    "**Largest fall from a peak** (*maximum drawdown*). The worst loss of an investor who entered at the worst moment. It is one event of one history: another history would give another number.": "**最大回撤**（maximum drawdown）。在最倒霉的时刻入场的投资者会亏多少。它只是一段历史里的一个事件，换一段历史，数字就不同。",
    r"**Value at risk.** The loss that is not exceeded with probability $\beta$. With $\beta$ = «beta», one week out of 20 is worse. It does not say how much worse.": r"**Value at risk（VaR）。** 以概率 $\beta$ 不会超过的亏损。$\beta$ = «beta» 时，20 周里有一周比它更糟。至于糟多少，它没有说。",
    r"**Conditional value at risk.** The mean loss in the worst $1-\beta$ of the cases. This formula [@Rockafellar2000] turns it into a linear program: the $\eta$ that gives the minimum is the VaR.": r"**Conditional value at risk（CVaR）。** 最差的 $1-\beta$ 那部分情况的平均亏损。这个公式 [@Rockafellar2000] 把它变成线性规划，取到最小值的 $\eta$ 就是 VaR。",
    "**Turnover.** All buys and sells of a year, in multiples of the NAV. High turnover needs a strong forecast to pay for its costs.": "**换手。** 一年里所有买入和卖出的总和，以 NAV 的倍数表示。换手越高，越需要强的预测才能赚回成本。",
    "**Leverage.** The sum of all positions, long and short, each one weighted by its volatility divided by 15%.": "**杠杆。** 所有仓位（多头和空头）之和，每个仓位先乘以它的波动率再除以 15%。",
    "**Weeks that start above a limit.** The book of last week breaks a limit when the new decision begins, so the fund must sell first. This is the *forced selling* that the study is about. The size of the excess matters too: 0.1% above a limit is not a crisis.": "**开始时超限的周。** 新一次决策开始时，上周的持仓已经超限，基金必须先卖出。这就是本研究关心的*被迫卖出*。超出多少也很重要：超限 0.1% 算不上危机。",
    r"**Breaches as the model sees them.** CC promises that a limit breaks with probability at most $\varepsilon$. This promise is checked with the rule of the model itself, where a rise of volatility tightens the leverage limit only.": r"**按模型的口径统计超限。** CC 承诺超限的概率不超过 $\varepsilon$。检查这个承诺时，用的是模型自己的规则：波动率上升只会收紧杠杆限额。",
    "***Wait and see.*** The mean cost if the week were known before deciding. Nobody can do this.": "***Wait and see（WS）。*** 如果决策前就知道下周会怎样，平均成本是多少。没人能做到。",
    "***Recourse problem.*** The cost of the decision made with all scenarios: the stochastic program.": "***Recourse problem（RP）。*** 考虑所有情景后做出的决策的成本，也就是随机规划。",
    "***Mean-value decision.*** The cost, over all scenarios, of the decision made for the average week.": "***Mean-value decision（EEV）。*** 只按平均一周做出的决策，放到所有情景里的成本。",
    "**Value of the stochastic solution.** What is lost by planning for the average week. Zero means that the average was enough.": "**随机解的价值（VSS）。** 只按平均一周做计划会损失多少。为零说明看平均就够了。",
    "**Expected value of perfect information.** The most that a perfect forecast would be worth. It is large in every market and is not a target.": "**完美信息的期望价值（EVPI）。** 完美的预测最多值多少。它在任何市场都很大，不是一个能追求的目标。",
    r"""
- **Standard error of a Sharpe ratio**: about $1/\sqrt{\text{years}}$, so 0.38 for seven years. The app
  computes it with a correction for returns that depend on the weeks before.
- **p-value of a difference**: how often two equally good methods would give a difference at least this large.
  A small value is a hint; it is not the probability that one method is better.
- **Corrected p-value**: with 21 pairs of methods, some small p-values appear by luck. The correction
  multiplies each one by 21.
- **In-sample**: validation chose the settings, so its results flatter the methods. Only the test years are a
  fair check, and they are one history.
""": r"""- **Sharpe 的标准误**：大约是 $1/\sqrt{\text{years}}$，七年就是 0.38。应用在计算时还修正了收益的前后相关。
- **差异的 p-value**：如果两种方法其实一样好，有多大概率出现至少这么大的差异。它小只是一个提示，并不是“某种方法更好”的概率。
- **校正后的 p-value**：七种方法有 21 对组合，光靠运气也会出现几个很小的 p-value。校正就是把每个都乘以 21。
- **样本内**：参数是用验证期选的，所以验证期的结果对各方法都偏好看。只有测试期才是公平的检验，而它也只是一段历史。""",
    """
**By hand.** Five equally likely losses: 1, 2, 3, 4 and 10. At the 80% level the VaR is «hand_var» and the
CVaR is «hand_cvar», the mean of the worst fifth. At 60% they are «hand_var60» and «hand_cvar60», the mean of
4 and 10.
""": "**手算一遍。** 五种可能的亏损，概率相等：1、2、3、4 和 10。在 80% 水平下，VaR 是 «hand_var»，CVaR 是 «hand_cvar»，也就是最差五分之一的均值。在 60% 水平下，它们是 «hand_var60» 和 «hand_cvar60»，后者是 4 和 10 的均值。",
    "Measures": "指标",
    "What was earned, and how smoothly": "赚了多少，过程有多平稳",
    "Bad weeks": "坏的周",
    "Trading and limits": "交易与限额",
    "The value of thinking in scenarios": "用情景思考的价值",
    "How sure is a number?": "一个数字有多可靠？",
    "Reliability: the seven methods": "可信度：七种方法",
    "the measures of a run": "一次运行的各项指标",
    "the test of a difference": "差异的检验",
    "VSS and EVPI": "VSS 和 EVPI",
    "##### Try it on a real decision": "##### 用真实决策试一试",
    "Method": "方法",
    "Level β": "水平 β",
    "VaR {level}%:": "VaR {level}%：",
    "CVaR {level}%:": "CVaR {level}%：",
    "Loss of the book of {method} in {count} possible weeks": "{method} 的持仓在 {count} 种可能的下周里的亏损",
    "With β = {level}%, the CVaR is the mean of the worst {tail} of the {count} scenarios: {cvar} of the NAV. The higher the level, the fewer weeks it rests on.": "β = {level}% 时，CVaR 是 {count} 个情景里最差 {tail} 个的均值：NAV 的 {cvar}。水平越高，它依据的情景就越少。",
    "##### The three costs in one week": "##### 一周里的三种成本",
    "week": "周",
    "less than 0.01": "不到 0.01",
    "cost of the decision, basis points of NAV": "决策的成本，NAV 的基点数",
    "Cost, bp": "成本，bp",
    "Decision of {date}, two-stage model without CVaR": "{date} 的决策，不含 CVaR 的两阶段模型",
    "A cost below zero is a gain. VSS: {vss} bp; planning for the average week loses almost nothing here. EVPI = {evpi} bp: knowing the week would be worth a lot, but nobody does. With the CVaR in the objective, ignoring the spread costs {vss_lam} bp.": "成本低于零表示赚钱。VSS：{vss} bp，在这里只按平均一周做计划几乎没有损失。EVPI = {evpi} bp：提前知道下周当然很值钱，但没人能知道。如果目标函数里有 CVaR，忽略分散程度的代价是 {vss_lam} bp。",
    """
*A plan over several weeks has one decision for every possible past. How is such a large model solved?*
""": "*一个跨越几周的计划，要为每一种可能的过去各做一个决策。这么大的模型怎么求解？*",
    """
SP-MS plans on a **tree**. Each dot is a moment at which the fund decides. It knows the branch that led there
and not the ones that follow, so the tree holds **one decision per dot**, not one per path. This rule has a
name, *non-anticipativity*: a plan may not use what is not yet known [@Birge2011, section 3.4].

The tree of SP-MS has 500 paths and 656 dots. The study solves it as one program and tests two methods that
cut it into pieces, because trees grow very fast with the number of weeks.
""": """SP-MS 在一棵**树**上做计划。每个点是基金要做决策的一个时刻。它知道自己是沿哪条分支走过来的，但不知道后面会走哪条，所以树上是**每个点一个决策**，而不是每条路径一个。这条规则叫 *non-anticipativity*（不可预知性）：计划不能用还不知道的信息 [@Birge2011, section 3.4]。

SP-MS 的树有 500 条路径和 656 个点。研究把它当成一个整体来求解，同时测试了两种把它拆开的方法，因为树会随着周数飞快变大。""",
    """
Write all decisions of all dots in one linear program and give it to a solver. This is the *extensive form*.
It is exact, and it is the reference for the two others. Its weak point is size: each new week multiplies the
number of dots.
""": "把所有点上的所有决策写进一个线性规划，交给求解器。这叫 *extensive form*。它是精确解，也是另外两种方法的参照。弱点是规模：每多一周，点的数量就成倍增加。",
    """
*Progressive hedging* [@Rockafellar1991] cuts the tree **by path**. Each path plans alone, as if it knew its
future. Then the paths that share a dot are asked to agree there, and so on until they do.
""": "*Progressive hedging*（PH）[@Rockafellar1991] **按路径**拆开这棵树。每条路径先各自做计划，好像知道自己的未来一样。然后要求经过同一个点的路径在那里达成一致，反复进行，直到真的一致。",
    "1. Plan alone": "1. 各自计划",
    "One small problem per path gives the plan $X_s$ of path $s$.": "每条路径解一个小问题，得到路径 $s$ 的计划 $X_s$。",
    "2. Average": "2. 取平均",
    r"At every shared dot, take the mean plan $\hat X$, weighted by the probabilities.": r"在每个共用的点上，按概率加权算出平均计划 $\hat X$。",
    "3. Charge the difference": "3. 给差异定价",
    r"Change the prices: $\pi_s\leftarrow\pi_s+\rho\,(X_s-\hat X_s)$.": r"更新价格：$\pi_s\leftarrow\pi_s+\rho\,(X_s-\hat X_s)$。",
    "4. Plan again": "4. 重新计划",
    "Each path solves its problem with these prices and a penalty for being far from the mean.": "每条路径带着这些价格，加上一项偏离均值的惩罚，再解一次自己的问题。",
    "The objective of path $s$ alone: its loss, with its part of the CVaR.": "路径 $s$ 自己的目标：它的亏损，加上它分摊的那部分 CVaR。",
    "The price that path $s$ pays for moving away from the others. The prices add to zero.": "路径 $s$ 偏离其他路径要付的价格。所有价格加起来为零。",
    r"The penalty: $\rho$ says how hard the paths are pushed to agree. Too small, they never agree; too large, they agree early on a poor plan.": r"惩罚项：$\rho$ 决定用多大的力气逼各路径一致。太小，永远不一致；太大，会过早统一到一个不好的计划上。",
    r"""
The method stops when the new plans are close to the last mean (first line), or after «ph_iterations»
iterations. The second line is a starting value for the penalty proposed by @Zehtabian2016. The study tries a
fixed penalty of 0.1, 1 or 10 times this value, and the **adaptive rule** of the same paper, which raises
$\rho$ when the paths disagree and lowers it when the mean moves too much.
""": r"新计划和上一次的均值足够接近时停止（第一行），或者最多迭代 «ph_iterations» 次。第二行是 @Zehtabian2016 建议的惩罚初始值。研究试了这个值的 0.1、1 和 10 倍作为固定惩罚，也试了同一篇论文里的**自适应规则**：路径之间分歧大时调高 $\rho$，均值变动太大时调低。",
    """
*Stochastic dual dynamic programming* [@Pereira1991; @Shapiro2011] cuts the tree **by week**. Standing at a
dot, the fund needs only one number about the future: what it will cost, given the wealth it holds. SDDP
learns this *cost to go* with straight lines, called **cuts**.
""": "*Stochastic dual dynamic programming*（SDDP）[@Pereira1991; @Shapiro2011] **按周**拆开这棵树。站在某个点上，基金对未来只需要知道一个数：以现在的财富，将来要付出多少成本。SDDP 用一些直线来逼近这个 *cost to go*，这些直线叫作 **cut**。",
    "1. Forward": "1. 向前走",
    "Draw 8 paths. Walk along each one, deciding with the present estimate of the future.": "抽取 8 条路径。沿着每条路径走一遍，按当前对未来的估计做决策。",
    "2. Backward": "2. 往回走",
    "From the last week to the first, solve the next week and add a cut: a line that is never above the true cost.": "从最后一周回到第一周，求解下一周的问题，并加上一条 cut：一条永远不会高于真实成本的直线。",
    "3. Compare": "3. 比较",
    "The first week now gives a *lower bound*. The exact cost of the present plan on the whole tree is an *upper bound*.": "这时第一周给出*下界*。当前计划在整棵树上的精确成本是*上界*。",
    "4. Repeat": "4. 重复",
    "Stop when the two bounds are within 0.01 bp.": "两个界相差不到 0.01 bp 时停止。",
    r"""
A cut has the form $\theta_l\ge e-E^\top(w_l,\eta)$: $\theta_l$ is the estimate of the future cost after
dot $l$, $w_l$ the money in each sleeve, $\eta$ the loss threshold of the CVaR, and $(e,E)$ come from the
dual solution of the next week. Dots of the same week and market state have the same possible futures, so they
share their cuts [@Lohndorf2019].

On a small tree the upper bound can be computed exactly. On a large one it is only estimated on simulated
paths, and the usual stopping test, *the lower bound is inside the interval of the simulated mean*, is
optimistic: here it would have stopped after «sddp_early» iterations, before the bounds met.
""": r"""Cut 的形式是 $\theta_l\ge e-E^\top(w_l,\eta)$：$\theta_l$ 是点 $l$ 之后未来成本的估计，$w_l$ 是每个 sleeve 里的资金，$\eta$ 是 CVaR 的亏损门槛，$(e,E)$ 来自下一周问题的对偶解。同一周、同一市场状态的点，后面可能的未来也相同，所以可以共用 cut [@Lohndorf2019]。

树小的时候，上界可以精确计算。树大的时候，只能在模拟路径上估计。常用的停止条件是*下界落在模拟均值的区间内*，它偏乐观：在这里，它会在 «sddp_early» 次迭代后就停下，而那时两个界还没有碰上。""",
    """
- **The extensive form** is exact, and fast enough for a weekly decision. With «paths_large» paths it still
  takes at most «ef_large» seconds.
- **SDDP** reached the optimum on every tree, in «sddp_few» to «sddp_many» iterations.
- **Progressive hedging** is less reliable: «ph_converged» of its «ph_runs» runs converged. «ph_wrong» of
  them, all with the adaptive rule, stopped «ph_low» to «ph_high» bp away from the optimum, and larger trees
  took «ph_minutes» minutes. A likely reason is the CVaR: it belongs to all paths together, and a path alone
  knows only its own loss.
""": """- **Extensive form** 是精确的，对每周一次的决策来说也够快。即使有 «paths_large» 条路径，最多也只要 «ef_large» 秒。
- **SDDP** 在每棵树上都找到了最优解，用了 «sddp_few» 到 «sddp_many» 次迭代。
- **Progressive hedging** 没那么可靠：«ph_runs» 次运行里有 «ph_converged» 次收敛。有 «ph_wrong» 次停在离最优解 «ph_low» 到 «ph_high» bp 的地方，它们用的都是自适应规则。更大的树要跑 «ph_minutes» 分钟。原因很可能是 CVaR：它属于所有路径的整体，而单独一条路径只知道自己的亏损。""",
    """
**A check on a known problem.** The farmer problem [@Birge2011, chapter 1] has a known answer: a
cost of «farmer» with the plan («farmer_plan»). The code of the study finds it with the extensive form, with
progressive hedging (fixed and adaptive) and with SDDP. A test repeats this at each change of the code.
""": "**用已知答案的问题检验。** Farmer problem（农夫问题）[@Birge2011, chapter 1] 的答案是已知的：成本 «farmer»，计划（«farmer_plan»）。研究的代码用 extensive form、progressive hedging（固定和自适应）和 SDDP 都得到了这个答案。每次改动代码，都会自动重跑这项检验。",
    "today": "今天",
    "in 1 week": "1 周后",
    "in 2 weeks": "2 周后",
    "in 3 weeks": "3 周后",
    "Solving the tree": "求解情景树",
    "A small tree: two possible outcomes per week, three weeks": "一棵小树：每周两种可能，共三周",
    "Drawn to explain, not from data. The eight paths share the first dot: they must share the first decision, the only one that is carried out. Next week a new tree is built.": "这是用来讲解的示意图，不是数据。八条路径共用第一个点，所以第一个决策必须相同，而且只有它会真正执行。到了下周，会重新建一棵树。",
    "1. The whole tree at once": "1. 整棵树一起解",
    "2. Progressive hedging: path by path": "2. Progressive hedging：一条路径一条路径地解",
    r"In step 4 of iteration $\nu$, path $s$ solves": r"在第 $\nu$ 次迭代的第 4 步，路径 $s$ 求解",
    "The stopping test and the reference penalty are": "停止条件和参考惩罚值是",
    "3. SDDP: week by week": "3. SDDP：一周一周地解",
    "What the study found": "研究的发现",
    "Algorithms: every run and its convergence": "算法：每次运行和它的收敛过程",
    "the tree": "情景树",
}
