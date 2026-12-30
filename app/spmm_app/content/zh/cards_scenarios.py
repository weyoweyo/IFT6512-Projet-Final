"""The cards of CC, SP and SP-CVaR."""

TEXTS = {
    "Choose the book now so that the probability of breaking any limit next week stays below a small number ε.": "现在选持仓，使下周超过任何一个限额的概率都低于一个很小的数 ε。",
    "The book held, the limits, the costs, the forecast α and «n_cc» scenarios of next week.": "旧持仓、限额、成本、预测 α，以及下周的 «n_cc» 个情景。",
    "The buys and sells, and which scenarios the model gives up on.": "买卖多少，以及模型放弃哪些情景。",
    "The returns of the week and the change of volatility.": "这一周的收益和波动率的变化。",
    "Nothing is planned. A limit that breaks is repaired by the next decision, at a cost that the model does not see.": "没有任何计划。超限要等下一次决策来修复，而这部分成本模型看不到。",
    "today's buys and sells; long and short positions after them": "今天的买入和卖出；之后的多头和空头仓位",
    r"mean return over the scenarios; equal to the forecast $\alpha_t$": r"所有情景的平均收益；等于预测 $\alpha_t$",
    "scenario; its probability": "情景；它的概率",
    "$1/N$ each": "每个 $1/N$",
    "for each of the 24 limits, use minus what is allowed after scenario $s$": "24 个限额各自在情景 $s$ 之后的使用量减去允许量",
    "0 or less: respected": "不大于 0：没有超限",
    "1 if the model gives up on scenario $s$, 0 if all limits must hold in it": "1 表示放弃情景 $s$，0 表示在这个情景下必须满足所有限额",
    "largest accepted probability that a limit breaks": "可以接受的最大超限概率",
    "«eps» here": "这里是 «eps»",
    "constant large enough to switch a limit off": "足够大的常数，用来让某个限额失效",
    "one per scenario and limit": "每个情景、每个限额各一个",
    r"If $\delta_s=0$, all 24 limits must hold after scenario $s$. If $\delta_s=1$, the right-hand side is so large that the constraint disappears: the model gives up on that scenario.": r"如果 $\delta_s=0$，情景 $s$ 之后必须满足全部 24 个限额。如果 $\delta_s=1$，右边非常大，约束等于不存在：模型放弃了这个情景。",
    "A scenario is kept or given up; there is nothing in between.": "一个情景要么保留，要么放弃，没有中间状态。",
    r"The scenarios given up have a total probability of at most $\varepsilon$: with «n_cc» equally likely scenarios and $\varepsilon$ = «eps», at most «given_up» of them.": r"被放弃的情景，总概率不超过 $\varepsilon$：«n_cc» 个等概率的情景，$\varepsilon$ = «eps»，最多放弃 «given_up» 个。",
    "«n_cc» weeks drawn from the pool of past weeks, with more weight on weeks that began with a similar VIX, and shifted so that their mean is the forecast. A scenario acts on the limits in two ways: returns move the positions and the NAV, and a rise in volatility lowers the leverage that is allowed. After solving, the breach probability of the chosen book is measured on the *whole* pool, most of which the model never saw.": "从情景池里抽 «n_cc» 个历史周，开始时 VIX 和今天相近的周权重更大，再平移到均值等于预测。情景从两方面影响限额：收益会改变仓位和 NAV；波动率上升会降低允许的杠杆。求解之后，再用*整个*情景池来测量所选持仓的超限概率，池里大部分情景模型都没见过。",
    "Mixed-integer linear program (MILP), called Form A": "混合整数线性规划（MILP），称为 Form A",
    "HiGHS, branch and bound; it stops within 0.01 bp of NAV of the optimum, or after «mip_seconds» seconds": "HiGHS，分支定界；离最优值不到 0.01 bp 的 NAV 时停止，或者 «mip_seconds» 秒后停止",
    r"The search needs a good start and tight constants. The start is the book of **Form B**, a linear program that asks for a little more than the chance constraint (see *Theory*). Each $\bar M$ is computed for its scenario and its limit from the largest book that the caps allow: with one large constant for all, the relaxation in which $\delta_s$ may be a fraction would constrain almost nothing, and the search would be much longer.": r"搜索需要好的起点和尽量小的常数。起点是 **Form B** 的持仓，它是一个线性规划，要求比机会约束稍严（见*理论*）。每个 $\bar M$ 都针对自己的情景和限额，按仓位上限允许的最大持仓来计算。如果所有地方共用一个很大的常数，把 $\delta_s$ 放宽成小数之后，约束就几乎不起作用，搜索会长得多。",
    r"accepted breach probability, $\varepsilon$": r"可接受的超限概率，$\varepsilon$",
    r"Two steps. On the 24 dates, a value stays in the list if the breach probability measured on the whole pool is at most $2\varepsilon$ on average (all three stayed). Then the highest score S on the validation years.": r"分两步。先看 24 个日期：在整个情景池上测得的超限概率平均不超过 $2\varepsilon$ 的值才保留（三个都保留了）。再取验证期分数 S 最高的。",
    "form of the model": "模型形式",
    "A (binary), B (CVaR)": "A（0-1 变量）、B（CVaR）",
    "Form A is exact on the sample; it is kept because its median time on the 24 dates is below 20 seconds.": "Form A 在样本上是精确的；它在 24 个日期上的求解时间中位数不到 20 秒，所以保留。",
    "scenarios, $N$": "情景数，$N$",
    r"Fixed in advance: with $\varepsilon=1\%$, fewer than 100 scenarios would allow none to be given up.": r"事先定好：$\varepsilon=1\%$ 时，如果情景少于 100 个，就一个都不能放弃。",
    "Look at the scenarios in which a limit breaks before any forced trade: the model accepts at most «given_up» among the scenarios that it saw. The figure shows another sample of the same week, so it can hold more of them.": "看看哪些情景在被迫交易之前就已经超限：在模型见过的情景里，它最多接受 «given_up» 个。图上用的是同一周的另一组样本，所以可能会多几个。",
    r"On the 24 dates, a book chosen without the constraint breaks a limit with a probability of «plain_calm» on calm dates and «plain_stress» on stress dates; both forms bring it below $\varepsilon$ on average, for at most «cc_cost» bp of NAV per week. In validation CC earned «ret_v» per year against «cash_v» for cash. In the test it had the highest return, «ret_t» per year (cash: «cash_t»), and a Sharpe ratio of «sharpe_t»; but it earned this in two years, 2020 («year_2020») and 2025 («year_2025»), and lost «other_years» over the five others together. After a correction for the 21 pairs of methods, its lead is not significant. Measured as in the model, a limit broke in «cc_breach_v» of the validation weeks and «cc_breach_t» of the test weeks, against a target of «eps».": r"在 24 个日期上，不加这个约束选出的持仓，超限概率在平静日是 «plain_calm»，在压力日是 «plain_stress»；两种形式都能把它平均降到 $\varepsilon$ 以下，代价每周最多 «cc_cost» bp 的 NAV。验证期里 CC 每年收益 «ret_v»，现金是 «cash_v»。测试期它的收益最高，每年 «ret_t»（现金：«cash_t»），Sharpe 是 «sharpe_t»；但这些钱是在两年里赚到的，2020 年（«year_2020»）和 2025 年（«year_2025»），其余五年合计亏了 «other_years»。对 21 对方法做校正之后，它的领先并不显著。按模型里的口径衡量，验证期有 «cc_breach_v» 的周超限，测试期有 «cc_breach_t»，而目标是 «eps»。",
    "The setting has a plain meaning: a probability that a risk manager can discuss.": "参数的含义很直白：一个可以和风控经理讨论的概率。",
    "It covers all 24 limits together, with the joint behaviour of the 30 instruments.": "同时覆盖 24 个限额，并考虑 30 个品种怎样一起变动。",
    "It keeps a margin for a bad week, so forced sales are rare.": "为坏的一周留出余地，所以很少被迫卖出。",
    "It counts the breaches and ignores their size: a scenario given up may be a very bad one.": "只数超限的次数，不管超了多少：被放弃的情景可能非常糟糕。",
    "A probability of 1% estimated from «n_cc» scenarios rests on two or three of them.": "用 «n_cc» 个情景估计 1% 的概率，实际上只靠其中两三个。",
    "An integer program: the slowest of the seven, and its time varies from week to week.": "是整数规划：七种方法里最慢的，而且每周的求解时间都不一样。",
    "Two ways to keep a margin: a cap on a probability, or a penalty on the variance.": "留余地的两种办法：给概率设上限，或者对方差加惩罚。",
    "Counting the bad weeks, or measuring how bad they are.": "是数一数坏周有几个，还是衡量坏周有多坏。",
    r"""A *chance constraint* asks that a condition holds with a given probability [@Charnes1959]. Here it is a **joint** one [@Birge2011, section 3.2]:

$$\mathbb{P}\bigl[G(x,\xi)\le 0\bigr]\ge 1-\varepsilon ,$$

one probability for the 24 limits together, which is stricter than the same probability for each limit alone. The set of books that satisfy it is not convex in general: it is a union, over the ways to choose the scenarios given up, of convex sets. This is why the sampled form needs binary variables [@Luedtke2008].

**Form B** replaces the probability by a conditional value-at-risk [@Nemirovski2007]. Let $Y$ be the largest entry of $G$. Then

$$\mathrm{CVaR}_{1-\varepsilon}(Y)\le 0\;\Rightarrow\;\mathbb{P}[Y>0]\le\varepsilon ,$$

because the CVaR is never below the VaR. The condition on the left is convex, and on a sample it is a linear program with 6,365 constraints. It asks for more than the chance constraint does, so on the 24 dates its breach probability is well below that of Form A, for a higher cost (see the page *Stochastic programming*).""": r"""*Chance constraint（机会约束）* 要求某个条件以给定的概率成立 [@Charnes1959]。这里用的是**联合**机会约束 [@Birge2011, section 3.2]：

$$\mathbb{P}\bigl[G(x,\xi)\le 0\bigr]\ge 1-\varepsilon ,$$

24 个限额共用一个概率，这比让每个限额各自满足同样的概率更严。满足它的持仓集合一般不是凸集：选定放弃哪些情景之后得到一个凸集，而整个集合是所有这些凸集的并集。所以抽样之后的形式需要 0-1 变量 [@Luedtke2008]。

**Form B** 用条件风险价值（CVaR）代替概率 [@Nemirovski2007]。设 $Y$ 是 $G$ 中最大的分量，那么

$$\mathrm{CVaR}_{1-\varepsilon}(Y)\le 0\;\Rightarrow\;\mathbb{P}[Y>0]\le\varepsilon ,$$

因为 CVaR 永远不低于 VaR。左边的条件是凸的，在样本上就是一个有 6,365 个约束的线性规划。它比机会约束更严，所以在 24 个日期上，它的超限概率远低于 Form A，成本也更高（见*随机规划*页面）。""",
    "both forms": "两种形式",
    r"the constants $\bar M$": r"常数 $\bar M$",
    "the breach probability": "超限概率",
    "Each position moves with its return; then the forced trades are added. This gives the book $g_s$ of next week.": "每个仓位先随收益变动，再加上被迫交易，得到下周的持仓 $g_s$。",
    r"The 24 limits of next week, on the new NAV $V_s$. If volatility rises, less leverage is allowed. What is still too much goes into $\zeta_s$.": r"下周的 24 个限额，按新的 NAV $V_s$ 计算。波动率上升时，允许的杠杆变小。仍然超出的部分记入 $\zeta_s$。",
    "Forced trades are capped by the liquidity of the market.": "被迫交易的大小受市场流动性限制。",
    "returns of the week; volatility multiplier": "这一周的收益；波动率倍数",
    "return; 1 = unchanged": "收益；1 = 不变",
    "forced buys and sells after scenario $s$": "情景 $s$ 之后的被迫买入和卖出",
    "long and short positions after the forced trades": "被迫交易之后的多头和空头仓位",
    "NAV after the week, before the forced trades": "这一周之后、被迫交易之前的 NAV",
    "loss of the week, with the cost of the forced trades": "这一周的亏损，包含被迫交易的成本",
    r"""The loss of the week in scenario $s$ holds the cost of the forced trades, which is higher when markets are nervous ($\sigma_s>1$):

$$\ell_s=1-V_s+\sigma_s\,c^\top(v^+_s+v^-_s)$$""": r"""情景 $s$ 下的周亏损包含被迫交易的成本，市场紧张时（$\sigma_s>1$）这个成本更高：

$$\ell_s=1-V_s+\sigma_s\,c^\top(v^+_s+v^-_s)$$""",
    "«n» weeks drawn from the pool of past weeks, with more weight on weeks that began with a similar VIX, and rescaled to today's volatility. The sample is shifted so that its mean is exactly the forecast (*mean-matched*): without this, luck in the draw looks like a gain, and the model takes positions for it.": "从情景池里抽 «n» 个历史周，开始时 VIX 和今天相近的周权重更大，再调整到今天的波动率水平。样本平移过，均值正好等于预测（*mean-matched*）：不这样做，抽样的运气就会看起来像收益，模型会为它建仓。",
    "Choose the book that loses the least on average over many possible next weeks, counting the trades that each of them would force.": "对很多个可能的下周求平均，选平均亏损最小的持仓，并把每个情景会引起的被迫交易也算进去。",
    "The book held, the limits, the costs, the forecast α and «n» scenarios of next week.": "旧持仓、限额、成本、预测 α，以及下周的 «n» 个情景。",
    "The buys and sells: one book, the same for all scenarios.": "买卖多少：只有一个持仓，对所有情景都一样。",
    "The returns of the week and the change of volatility: one of the scenarios.": "这一周的收益和波动率的变化：情景中的某一个。",
    "The forced trades of that scenario, just enough to bring the book back inside its limits at the lowest cost.": "这个情景下的被迫交易，用最低的成本，刚好让持仓回到限额之内。",
    "Expected loss: costs of today, minus the expected gain, plus the average cost of the forced trades.": "预期亏损：今天的成本，减去预期收益，加上被迫交易的平均成本。",
    "Penalty on limits that stay broken after the forced trades: 5 bp of NAV for each 1% of a limit.": "被迫交易之后仍然超限的惩罚：每超出限额的 1%，罚 5 bp 的 NAV。",
    "All of these hold **for every scenario** $s$. Only the book of today is common to them: it must be chosen before the scenario is known.": "这些约束对**每个情景** $s$ 都要成立。各个情景共用的只有今天的持仓，因为它必须在情景揭晓之前选好。",
    "Linear program (LP): all scenarios written in one problem, the extensive form": "线性规划（LP）：所有情景写进同一个问题，也就是 extensive form",
    "Each scenario adds its own block of variables and constraints, and only the 120 variables of today's book link the blocks. This shape is what the L-shaped method uses to split a large problem into one small problem per scenario [@Birge2011, section 5.1]. With «n» scenarios the whole problem solves in less than a second, so no decomposition is needed.": "每个情景带来自己的一块变量和约束，把各块连在一起的只有今天持仓的 120 个变量。L-shaped 方法正是利用这种结构，把一个大问题拆成每个情景一个小问题 [@Birge2011, section 5.1]。这里只有 «n» 个情景，整个问题不到一秒就能解完，所以不需要分解。",
    "«n», mean-matched": "«n»，mean-matched",
    "The smallest $N$ whose book costs at most «gap_bp» bp more than the true optimum of the whole pool, and that solves in less than «time_s» seconds (24 dates, 20 samples per size).": "满足两个条件的最小的 $N$：持仓的代价比整个情景池上的真正最优值最多高 «gap_bp» bp，而且求解不到 «time_s» 秒（24 个日期，每种样本量 20 组样本）。",
    r"weight of the CVaR, $\lambda$": r"CVaR 的权重，$\lambda$",
    "By definition: SP looks at the average loss only.": "由定义决定：SP 只看平均亏损。",
    "Compare the book with that of B2 on the same date. Then look at the loss by scenario: the distribution is wide, but this model sees only its mean.": "先和同一天 B2 的持仓比一比，再看各个情景下的亏损：分布很宽，但这个模型只看得到它的均值。",
    "The value of the stochastic solution is almost zero: the median VSS is «vss_median» bp, and it is above 0.01 bp in only «vss_share» of the weeks. As long as no limit breaks, the loss is a linear function of the returns, and the average loss is then the loss of the average week, which is what B2 minimizes. Only forced trades break this equality, and they are cheap. So SP and B2 hold almost the same books (correlation of the weekly returns «corr»), with a leverage of «lev_v» on average and falls of «dd_v» and «dd_t» from a peak. Perfect foresight of the week would be worth «evpi» bp per week: the forecasts know very little.": "随机解的价值几乎为零：VSS 的中位数是 «vss_median» bp，高于 0.01 bp 的周只有 «vss_share»。只要没有超限，亏损就是收益的线性函数，平均亏损就等于平均周的亏损，而这正是 B2 最小化的东西。只有被迫交易会打破这个等式，而它们很便宜。所以 SP 和 B2 的持仓几乎一样（周收益的相关系数是 «corr»），平均杠杆 «lev_v»，从高点的最大跌幅是 «dd_v» 和 «dd_t»。如果能完全预知下一周，每周值 «evpi» bp：可见预测知道的东西很少。",
    "It plans what a real fund must do after a bad week, with its cost.": "它会计划真实基金在坏的一周之后必须做的事，并计入成本。",
    "A linear program, fast and exact on its sample; RP, EEV, WS and so VSS and EVPI follow from it.": "是线性规划，解得快，在样本上是精确的；RP、EEV、WS 都能由它得到，VSS 和 EVPI 也就有了。",
    "It is neutral to risk: two books with the same average loss are equal to it, however wide the losses of one of them.": "风险中性：两个平均亏损相同的持仓，对它来说没有区别，哪怕其中一个的亏损分布宽得多。",
    "It still goes up to its limits: it starts «above_t» of the test weeks above one, «far_t» by more than 5%.": "它仍然贴着限额走：测试期有 «above_t» 的周开始时超限，超出 5% 以上的有 «far_t»。",
    "The value of the stochastic solution (VSS), seen in a backtest.": "在回测里看随机解的价值（VSS）。",
    r"What the dislike of large losses changes: the same model with $\lambda>0$.": r"厌恶大额亏损会改变什么：同一个模型，只是 $\lambda>0$。",
    r"""This is a two-stage stochastic linear program **with recourse** [@Dantzig1955; @Birge2011, chapter 3]. In general form,

$$\begin{aligned}\min_x\;&c^\top x+\mathbb{E}\bigl[Q(x,\xi)\bigr]\\ Q(x,\xi)=\min_{y\ge 0}\;&q(\xi)^\top y\\ \text{such that }&Wy=h(\xi)-T(\xi)x,\end{aligned}$$

where $x$ is decided *here and now* and $y$, the recourse, after $\xi$ is seen. The matrix $W$ is the same in every scenario (*fixed recourse*), and the slack $\zeta_s$ can absorb any breach, so every book of today has a feasible recourse (*relatively complete recourse*). With a finite list of scenarios, $\mathbb{E}[Q]$ is a sum, and everything becomes one linear program.

**Three values** [@Birge2011, chapter 4]. RP is the optimum of this problem. EEV is the average cost of the book of B2 under the same scenarios. WS, *wait and see*, is the average cost if each scenario were known before choosing. For a minimization, $\mathrm{WS}\le\mathrm{RP}\le\mathrm{EEV}$ (true in all «weeks» validation weeks), and

$$\begin{aligned}\mathrm{VSS}&=\mathrm{EEV}-\mathrm{RP},\\ \mathrm{EVPI}&=\mathrm{RP}-\mathrm{WS}.\end{aligned}$$

**Sampling** (sample average approximation, SAA). With $N$ sampled scenarios instead of the whole pool, the optimum is too optimistic on average, $\mathbb{E}[\hat v_N]\le v^*\le F(\hat x_N)$, where $F$ is the true cost of the sampled book [@Mak1999; @Shapiro2021]. The pool is finite, so the study computes both sides exactly.""": r"""这是一个**带 recourse（补救）** 的两阶段随机线性规划 [@Dantzig1955; @Birge2011, chapter 3]。一般形式是

$$\begin{aligned}\min_x\;&c^\top x+\mathbb{E}\bigl[Q(x,\xi)\bigr]\\ Q(x,\xi)=\min_{y\ge 0}\;&q(\xi)^\top y\\ \text{such that }&Wy=h(\xi)-T(\xi)x,\end{aligned}$$

其中 $x$ 要*现在就决定*（here and now），$y$ 是 recourse，看到 $\xi$ 之后再决定。矩阵 $W$ 在每个情景里都一样（*fixed recourse*）；松弛变量 $\zeta_s$ 能吸收任何超限，所以今天无论选什么持仓，都有可行的 recourse（*relatively complete recourse*）。情景的个数有限时，$\mathbb{E}[Q]$ 就是一个求和，整个问题变成一个线性规划。

**三个值** [@Birge2011, chapter 4]。RP 是这个问题的最优值。EEV 是 B2 的持仓在同样情景下的平均代价。WS（*wait and see*）是先看到情景再做选择时的平均代价。对最小化问题，$\mathrm{WS}\le\mathrm{RP}\le\mathrm{EEV}$（验证期 «weeks» 周全部成立），并且

$$\begin{aligned}\mathrm{VSS}&=\mathrm{EEV}-\mathrm{RP},\\ \mathrm{EVPI}&=\mathrm{RP}-\mathrm{WS}.\end{aligned}$$

**抽样**（sample average approximation，SAA）。用 $N$ 个抽样情景代替整个情景池，得到的最优值平均来说过于乐观：$\mathbb{E}[\hat v_N]\le v^*\le F(\hat x_N)$，其中 $F$ 是抽样得到的持仓的真实代价 [@Mak1999; @Shapiro2021]。情景池是有限的，所以本研究精确地算出了两边的值。""",
    "the linear program": "线性规划",
    "RP, EEV and WS": "RP、EEV 和 WS",
    "The two-stage model with a dislike of bad weeks: it also pays for the average loss of the worst 5% of the scenarios.": "在两阶段模型上加入对坏周的厌恶：最差 5% 情景的平均亏损也要计入代价。",
    "The same as SP: the book held, the limits, the costs, the forecast α and «n» scenarios.": "和 SP 相同：旧持仓、限额、成本、预测 α，以及 «n» 个情景。",
    "The buys and sells, and a loss threshold η.": "买卖多少，以及亏损的门槛 η。",
    "The forced trades of that scenario.": "这个情景下的被迫交易。",
    r"level of the CVaR: it looks at the worst $1-\beta$ of the scenarios": r"CVaR 的水平：看最差的 $1-\beta$ 的情景",
    "loss threshold; at the optimum, the VaR": "亏损的门槛；在最优解处等于 VaR",
    "part of the loss of scenario $s$ above the threshold": "情景 $s$ 的亏损中超过门槛的部分",
    "weight of the CVaR against the average loss": "CVaR 相对于平均亏损的权重",
    "«lam» here": "这里是 «lam»",
    "As in SP: the expected loss and the penalty on limits that stay broken.": "和 SP 相同：预期亏损，加上仍然超限的惩罚。",
    r"The CVaR of the loss: the threshold, plus the average excess over it in the bad scenarios. With «n» scenarios and $\beta$ = «beta», it is the mean loss of the five worst ones.": r"亏损的 CVaR：门槛，加上坏情景里平均超出门槛的部分。在 «n» 个情景、$\beta$ = «beta» 时，它就是最差五个情景的平均亏损。",
    "How many units of average loss the fund would pay to have one unit of CVaR less.": "为了让 CVaR 减少一个单位，基金愿意付出多少单位的平均亏损。",
    "The excess of the loss over the threshold…": "亏损超过门槛的部分……",
    "…or zero if the loss is below it. The minimization makes $z_s$ the larger of the two.": "……如果亏损低于门槛，就是零。最小化会让 $z_s$ 取两者中较大的一个。",
    "Linear program (LP), in extensive form": "线性规划（LP），extensive form",
    r"Compared with SP, 101 variables ($\eta$ and the $z_s$) and «n» constraints are enough to measure the worst weeks: a risk measure defined by a quantile becomes linear. The price is that the $z_s$ link all the scenarios through $\eta$, which makes methods that treat each scenario alone harder to use.": r"和 SP 相比，只多了 101 个变量（$\eta$ 和各个 $z_s$）和 «n» 个约束，就能衡量最差的那些周：一个由分位数定义的风险度量变成了线性的。代价是各个 $z_s$ 通过 $\eta$ 把所有情景连在了一起，逐个处理情景的方法就更难用了。",
    "Highest score S on validation among the values whose volatility is at least half that of B1, so that holding cash cannot be chosen.": "在波动率至少达到 B1 一半的取值里，选验证期分数 S 最高的；这样就不会选中“全部持有现金”。",
    r"level, $\beta$": r"水平，$\beta$",
    "The usual level for weekly risk; fixed in advance.": "周度风险常用的水平；事先定好。",
    "From the sample-size study, as for SP. The CVaR then rests on five scenarios, which is a limit of the study.": "和 SP 一样，来自样本量实验。这样 CVaR 只靠五个情景，这是本研究的一个局限。",
    r"Look at the two terms against each other: the expected gain, and $\lambda$ times the CVaR. When the second is larger, the model keeps its book only because selling costs too. From cash it would hold nothing on any of the 24 dates.": r"把两项放在一起比：预期收益，和 $\lambda$ 乘以 CVaR。如果后者更大，模型还留着持仓，只是因为卖出也要花钱。如果从现金开始，这 24 个日期它一个仓位都不会建。",
    r"$\lambda$ does not act like a smooth dial. Volatility falls from «lam_vol_0» per year at $\lambda=0$ to «lam_vol_002» at 0.02 and «lam_vol_005» at 0.05, and at 0.1 and above the book is empty in every week. At the chosen value the model opened a book in 2013 and then mostly let it shrink: its mean leverage was «lev_2013» in 2013 and «lev_2019» in 2019. It never started a test week above a limit, but it earned less than cash in both periods: «ret_v» per year against «cash_v», then «ret_t» against «cash_t». The random draw matters: over five draws of the scenarios its validation Sharpe ratio goes from «draw_low» to «draw_high».": r"$\lambda$ 不像一个可以平滑调节的旋钮。波动率从 $\lambda=0$ 时的每年 «lam_vol_0»，降到 0.02 时的 «lam_vol_002» 和 0.05 时的 «lam_vol_005»；到了 0.1 及以上，每一周都是空仓。用选定的值，模型在 2013 年建仓，之后大多任由它缩小：平均杠杆在 2013 年是 «lev_2013»，到 2019 年是 «lev_2019»。它在测试期没有一周开始时超限，但两个时期都没赚过现金：先是每年 «ret_v» 对 «cash_v»，然后是 «ret_t» 对 «cash_t»。随机抽样的影响不小：换五次情景抽样，验证期的 Sharpe 从 «draw_low» 到 «draw_high» 不等。",
    "It looks at the losses only, and at their size. The CVaR is coherent: spreading a book never raises it above the sum of its parts.": "只看亏损，而且看亏损的大小。CVaR 是一致性风险度量（coherent）：分散持仓之后，它不会超过各部分之和。",
    "Still a linear program.": "仍然是线性规划。",
    "The scenarios now change the book: with the CVaR term, the VSS is «vss_lam» bp per week.": "情景终于能改变持仓：有了 CVaR 项，VSS 是每周 «vss_lam» bp。",
    r"$\lambda$ decides *whether* to open a book, not *how large* it is (see *Theory*).": r"$\lambda$ 决定的是*要不要*建仓，而不是仓位*有多大*（见*理论*）。",
    "Five scenarios carry the CVaR, so the result depends on the draw.": "CVaR 只靠五个情景，所以结果随抽样变化。",
    r"What the dislike of large losses changes: $\lambda>0$ against $\lambda=0$.": r"厌恶大额亏损会改变什么：$\lambda>0$ 对比 $\lambda=0$。",
    "Scenarios and recourse against a covariance matrix.": "情景加 recourse，对比一个协方差矩阵。",
    "The same model with the advice of a plan over several weeks.": "同一个模型，加上一个往前看几周的计划。",
    r"""The **VaR** at level $\beta$ is the loss that is not exceeded with probability $\beta$. The **CVaR** is, roughly, the average of the losses beyond it. A quantile is hard to optimize, but @Rockafellar2000 showed that the CVaR is itself the solution of a small minimization:

$$\begin{aligned}\mathrm{CVaR}_\beta(\ell)=\min_\eta\;&\eta+\frac{1}{1-\beta}\\ &\times\mathbb{E}\bigl[\max(\ell-\eta,0)\bigr].\end{aligned}$$

The function is convex in $\eta$ and in the book, its minimum is reached at $\eta=\mathrm{VaR}_\beta$, and $\max(\ell_s-\eta,0)$ becomes the variable $z_s$ with two linear constraints.

**Why the size of the book is all or nothing.** Start from cash and forget the limits. If the book is doubled, the expected gain, the trading cost and the CVaR all double: the objective is *positively homogeneous*, $J(2x)=2\,J(x)$. So if some book has a negative objective, twice that book is better still, until a limit stops it; if none has, the optimum is to hold nothing. A variance, which is multiplied by four, would not do this: that is why B3 holds books of a moderate size. A CVaR *budget*, written as a constraint, would fix the size directly; it is the first extension proposed in the report.""": r"""水平 $\beta$ 的 **VaR** 是这样一个亏损值：实际亏损不超过它的概率是 $\beta$。**CVaR** 大致就是超过它的那些亏损的平均值。分位数很难优化，但 @Rockafellar2000 证明了 CVaR 本身就是一个小型最小化问题的解：

$$\begin{aligned}\mathrm{CVaR}_\beta(\ell)=\min_\eta\;&\eta+\frac{1}{1-\beta}\\ &\times\mathbb{E}\bigl[\max(\ell-\eta,0)\bigr].\end{aligned}$$

这个函数对 $\eta$ 和持仓都是凸的，在 $\eta=\mathrm{VaR}_\beta$ 处取到最小值；$\max(\ell_s-\eta,0)$ 则变成变量 $z_s$ 和两个线性约束。

**为什么持仓要么全有，要么全无。** 从现金出发，先不管限额。持仓加倍，预期收益、交易成本和 CVaR 都加倍：目标函数是*正齐次*的，$J(2x)=2\,J(x)$。所以只要有一个持仓的目标值为负，两倍的持仓就更好，一直到碰上限额为止；如果一个都没有，最优解就是空仓。方差不会这样，因为持仓加倍时它变成四倍：所以 B3 的持仓大小适中。如果把 CVaR *预算*写成约束，就能直接控制持仓的大小；这是报告里提出的第一个改进方向。""",
    "the linear program, with the CVaR rows": "线性规划，包含 CVaR 的几行约束",
    "the CVaR of a sample": "样本的 CVaR",
    "«n» weeks drawn from the pool of past weeks, with more weight on weeks that began with a similar VIX, and rescaled to today's volatility. The sample is shifted so that its mean is exactly the forecast (*mean-matched*): without this, luck in the draw looks like a gain, and the model takes positions for it. Here the spread of the scenarios matters, not only their mean.": "从情景池里抽 «n» 个历史周，开始时 VIX 和今天相近的周权重更大，再调整到今天的波动率水平。样本平移过，均值正好等于预测（*mean-matched*）：不这样做，抽样的运气就会看起来像收益，模型会为它建仓。这里起作用的不只是情景的均值，还有它们的分散程度。",
}
