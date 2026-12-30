"""The study: limits, scenarios, methods."""

TEXTS = {
    """
*What is the fund allowed to hold, and what does it pay to change its book?*
""": "*基金可以持有什么？改变持仓要付多少成本？*",
    r"""
Every position is a share of the NAV, positive when long and negative when short, split into $x^+\ge0$ and
$x^-\ge0$. A book is allowed when

$$B^+x^++B^-x^-\le\mathbf{1},$$

where each of the 24 rows is one limit divided by its cap, so that 1 always means *fully used*.
""": r"""每个仓位都用占 NAV 的比例表示，做多为正，做空为负，拆成 $x^+\ge0$ 和 $x^-\ge0$。持仓满足下面的条件才算合规：

$$B^+x^++B^-x^-\le\mathbf{1},$$

24 行里的每一行都是一个限额除以它的上限，所以 1 总是表示*用满了*。""",
    "Leverage": "杠杆",
    "Sum of all positions, long and short, each one weighted by its volatility": "所有仓位（多头和空头）按波动率加权后的总和",
    "«leverage» times the NAV": "NAV 的 «leverage» 倍",
    "Capital": "资金占用",
    "Cash used: the full value of a long ETF, half of a short one, the margin of a future": "占用的现金：ETF 多头按全额，空头按一半，期货按保证金",
    "90% of the NAV": "NAV 的 90%",
    "Net exposure by class": "各资产类别的净敞口",
    "Long minus short, both ways, in shares, bonds and commodities, weighted by volatility": "多头减空头，两个方向都算；分股票、债券、商品三类，按波动率加权",
    "«class_cap» times the NAV": "NAV 的 «class_cap» 倍",
    "Net exposure by currency": "各货币的净敞口",
    "Long minus short, both ways, in eight foreign currencies": "多头减空头，两个方向都算，共八种外币",
    "«currency_cap» times the NAV": "NAV 的 «currency_cap» 倍",
    """
**Risk weights.** In the leverage and class limits, an instrument with a volatility of 15% per year counts
once, one with 30% twice. When markets become nervous the weights rise, and the same book uses more of its
limits: this is how a calm book can break a limit without any trade.

**Two caps per instrument.** A trade is at most 10% of the usual daily volume of the instrument (median of
«volume_days» days), so that it fits in one day. A position is at most «position_multiple» such trades, and at
most «risk_cap» of risk-weighted exposure: without this second cap, the models put most of the book in a few
instruments.
""": """**风险权重。** 在杠杆和类别限额里，年波动率 15% 的品种算一倍，30% 的算两倍。市场紧张时权重会上升，同样的持仓就会占用更多限额。所以一个原本安稳的持仓，不做任何交易也可能超限。

**每个品种还有两个上限。** 单笔交易最多是该品种平时日成交量的 10%（取 «volume_days» 天的中位数），这样一天之内能做完。单个仓位最多是 «position_multiple» 笔这样的交易，而且风险加权后的敞口最多是 «risk_cap»。没有第二个上限的话，模型会把大部分仓位集中在少数几个品种上。""",
    r"""
For each unit traded, the backtest charges half of the bid–ask spread, a fee, and a market impact that grows
with the square root of the trade [@Toth2011]:

$$\begin{aligned}\text{cost per unit}=\;&\tfrac12\,\text{spread}+\text{fee}\\
&+0.7\;\sigma_{\text{day}}\sqrt{\frac{\text{trade}}{\text{daily volume}}}\end{aligned}$$

A cost that grows with the trade is not linear. To stay linear, the optimization models use **one constant**
$c_i$ per instrument: the cost of a trade of 1% of the NAV. So they find small trades a little too dear and
large ones too cheap; the backtest then charges the true cost to all methods alike.
""": r"""每交易一单位，回测收取一半的买卖价差、一笔手续费，再加上市场冲击。市场冲击随交易规模的平方根增长 [@Toth2011]：

$$\begin{aligned}\text{cost per unit}=\;&\tfrac12\,\text{spread}+\text{fee}\\
&+0.7\;\sigma_{\text{day}}\sqrt{\frac{\text{trade}}{\text{daily volume}}}\end{aligned}$$

成本随交易规模增长，就不再是线性的。为了保持线性，优化模型给每个品种用**一个常数** $c_i$：交易 NAV 的 1% 时的单位成本。这样一来，小单在模型眼里偏贵，大单偏便宜。回测再对所有方法一视同仁，按真实成本收费。""",
    """
**Other costs.** Short ETF positions pay 0.5% per year. Futures are moved to the next contract four times a
year, which costs a spread and two fees. Costs are never switched off in this study, and the lab does not
allow it either.

**Simpler than in a real fund.** The fund earns the bill rate on all its cash, also on margins and on what
short sales bring in; a broker keeps a part. Every short ETF pays the same 0.5%, although some are dear to
borrow, or cannot be borrowed. Every order is filled in full at one closing price. Each of these can flatter
the results.
""": """**其他成本。** ETF 空头每年付 0.5%。期货每年四次换到下一个合约，成本是一个价差加两笔手续费。本研究从不关闭成本，实验室里也不允许关闭。

**比真实基金简单的地方。** 基金的全部现金都按短期国债利率计息，包括保证金和做空得到的资金，而现实中经纪商会留下一部分。所有 ETF 做空都付同样的 0.5%，但有些很难借到，或者借券很贵。每笔订单都按同一个收盘价全部成交。这些简化都可能让结果偏好看。""",
    "Limits and costs": "限额与成本",
    "Twenty-four limits": "二十四个限额",
    "Limit": "限额",
    "Rows": "行数",
    "What it counts": "衡量什么",
    "Cap": "上限",
    "What a trade costs": "一笔交易要花多少钱",
    "the 24 limits and the caps": "24 个限额和各个上限",
    "the constant cost of the models": "模型使用的常数成本",
    "the cost charged by the backtest": "回测实际收取的成本",
    "Week": "周",
    "Instrument": "品种",
    "instrument": "品种",
    "Fund size": "基金规模",
    "date": "日期",
    "calm": "平静",
    "trade": "交易",
    "size of the trade, share of the NAV": "交易规模，占 NAV 的比例",
    "basis points of the trade": "交易额的基点数",
    "Cost of trading {ticker} on {date} (a {kind} date)": "在 {date}（{kind}日）交易 {ticker} 的成本",
    "The curve ends at the largest trade allowed, {largest} of the NAV{stops}. The models count {constant} bp whatever the size. A larger fund pays more: its trades weigh more in the same market.": "曲线画到允许的最大交易为止，也就是 NAV 的 {largest}{stops}。模型不管规模大小，都按 {constant} bp 计算。基金越大，付得越多，因为它的交易在同一个市场里占比更大。",
    " (the figure stops at 50%)": "（图只画到 50%）",
    """
Seven methods answer the same question every week: *which positions should the fund hold until next
week?* They get the same data, the same limits and the same costs. They differ in how they see next
week, and in what they dislike.
""": "七种方法每周回答同一个问题：*到下周为止，基金应该持有哪些仓位？* 它们拿到的数据、限额和成本都一样。不同的是怎样看待下周，以及不喜欢什么。",
    "equal risk from the five sleeves; no optimization": "五个 sleeve 各占相同的风险，不做优化",
    "a covariance matrix": "一个协方差矩阵",
    "a fixed target": "一个固定的目标",
    "the model of SP with one scenario": "和 SP 同一个模型，但只有一个情景",
    "its average": "它的均值",
    "no": "否",
    "expected gain minus a price on the variance": "预期收益减去方差的价格",
    "average and covariance": "均值和协方差",
    "yes: the variance": "是：方差",
    "a book that rarely breaks a limit": "很少会超限的持仓",
    "«n_cc» scenarios": "«n_cc» 个情景",
    "yes: the number of bad weeks": "是：坏情况出现的次数",
    "plans the trades that a bad week would force": "提前规划坏情况下被迫要做的交易",
    "«n» scenarios": "«n» 个情景",
    "the same, and dislikes large losses": "同上，并且不喜欢大额亏损",
    "yes: the size of the worst losses": "是：最坏的亏损有多大",
    "SP-CVaR, advised by a plan over «H» weeks": "SP-CVaR，再加上一个 «H» 周规划的建议",
    "a tree, then «n» scenarios": "先是一棵树，再是 «n» 个情景",
    "yes: as SP-CVaR": "是：和 SP-CVaR 一样",
    "book held before the decision; buys and sells; long and short positions after them": "决策前的持仓；买入和卖出；交易后的多头和空头仓位",
    "the 24 limits: each row is one limit, divided by its cap, so that 1 means *fully used*": "24 个限额：每行是一个限额除以它的上限，所以 1 表示*用满了*",
    "largest position and largest trade allowed in each instrument": "每个品种允许的最大仓位和最大交易",
    "what is still above a limit after today's trades; a large penalty keeps it at zero whenever possible": "今天交易之后仍然超限的部分；惩罚很大，所以只要做得到，它就是零",
    "returns of the 30 instruments in scenario $s$; how much volatility rises (1 = unchanged)": "情景 $s$ 中 30 个品种的收益；波动率上升的倍数（1 = 不变）",
    r"NAV after the week; use of each limit minus what is allowed. All limits hold when $G_s\le 0$": r"一周后的 NAV；每个限额的使用量减去允许量。$G_s\le 0$ 时所有限额都满足",
    "Net return per year": "年化净收益",
    "Sharpe ratio": "Sharpe",
    "volatility": "波动率",
    "Volatility per year": "年化波动率",
    "Largest fall from a peak": "从高点算起的最大回撤",
    "Turnover, NAV per year": "每年换手，NAV 的倍数",
    "Trading costs per year": "每年的交易成本",
    "Mean leverage (limit 4)": "平均杠杆（上限 4）",
    "Weeks that start above a limit": "开始时超限的周",
    "Methods": "方法",
    "*Sees next week as* {sees}.  \n*Dislikes risk:* {dislikes}.": "*怎样看下周：* {sees}。  \n*是否厌恶风险：* {dislikes}。",
    "What all the models share: notation and today's constraints": "所有模型共用的部分：符号和今天的约束",
    "method": "方法",
    "Compare with": "与之比较",
    "another method": "另一种方法",
    "Positions, trades and costs are shares of today's NAV, which is set to 1.": "仓位、交易和成本都表示成占今天 NAV 的比例，今天的 NAV 设为 1。",
    "Meaning": "含义",
    "##### Today's constraints": "##### 今天的约束",
    "The new book is the old one plus the trades. It respects the 24 limits (or pays the penalty $M_0$ = «M0» on what is still too much), the largest position and the largest trade.": "新持仓 = 旧持仓 + 交易。它要满足 24 个限额（超出的部分要付惩罚 $M_0$ = «M0»）、单个仓位的上限和单笔交易的上限。",
    "##### The fund one week later, before any new trade": "##### 一周后的基金，做任何新交易之前",
    r"Positions move with their returns ($\circ$ is the product entry by entry), and so does the NAV. In $\mathbf{1}_{\sigma_s}$ the entry of the leverage limit is $1/\sigma_s$: if volatility doubles, only half of the leverage is allowed.": r"仓位随收益变化（$\circ$ 表示逐项相乘），NAV 也一样。在 $\mathbf{1}_{\sigma_s}$ 里，杠杆限额对应的那一项是 $1/\sigma_s$：波动率翻倍，允许的杠杆就只剩一半。",
    "Known today": "今天已知",
    "Decided today": "今天决定",
    "Seen one week later": "一周后看到",
    "Decided one week later": "一周后决定",
    "Unit or value": "单位或取值",
    "**How to read it, term by term**": "**逐项解读**",
    "Class of problem": "问题类型",
    "Solver": "求解器",
    " ({integers} of them binary)": "（其中 {integers} 个是 0/1 变量）",
    "about ": "约 ",
    "Size": "规模",
    "{variables:,} variables{kinds}, {about}{constraints:,} constraints": "{variables:,} 个变量{kinds}，{about}{constraints:,} 个约束",
    "What": "项目",
    "At the frozen settings": "在冻结的参数下",
    "none": "无",
    "Tried: {tried}. ": "试过：{tried}。",
    "- **{name}**. {tried}Used: **{chosen}**. {why}": "- **{name}**。{tried}采用：**{chosen}**。{why}",
    "**Strengths**": "**优点**",
    "**Weaknesses**": "**缺点**",
    "**Compare it with**": "**和谁比较**",
    "**In the code of the study**": "**对应的研究代码**",
    "Measure": "指标",
    "Validation 2013–2019": "验证期 2013–2019",
    "Test 2020–2026": "测试期 2020–2026",
    "Cash earned «cash_v» and «cash_t» per year. The Scoreboard compares the seven methods.": "同期现金的年收益为 «cash_v» 和 «cash_t»。“总成绩”页面对七种方法做了比较。",
    r"**{date}**, a {kind} date (VIX {vix:.1f}). The fund held \${nav:,.1f} million. Leverage: {before} before the decision, {after} after it; the limit is 4. {look}": r"**{date}**，{kind}日（VIX {vix:.1f}）。基金规模 \${nav:,.1f}M。杠杆：决策前 {before}，决策后 {after}，上限是 4。{look}",
    "The book before and after": "决策前后的持仓",
    "Diamond: the position held. Dot: the position chosen. The line between them is the trade.": "菱形：原来的仓位。圆点：选定的仓位。两者之间的线就是交易。",
    "basis points of NAV": "NAV 的基点数",
    "Value, bp": "数值，bp",
    "What the decision is worth to the model": "这个决策对模型来说值多少",
    "Gains to the right, costs and the price of risk to the left, for one week. What remains can be negative: every other choice, keeping the old book included, looked worse.": "向右是收益，向左是成本和风险的价格，都按一周算。最后剩下的数可能是负的：其他选择（包括维持旧持仓）看起来更差。",
    "B1 minimizes nothing: this is what its trades look like with the forecast that the other methods use.": "B1 不做任何最小化，这里只是用其他方法的预测来看它的交易。",
    "limit": "限额",
    "share of the limit used": "限额的使用比例",
    "Share used": "使用比例",
    "The limits it uses most": "用得最多的限额",
    "100% is the limit. A book can start above it, because prices moved during the week before.": "100% 就是上限。持仓可能一开始就超过它，因为价格在过去一周里变了。",
    "What next week may bring: {count} scenarios": "下周可能发生什么：{count} 个情景",
    "The loss of the new book in each scenario of that week, today's costs included; {en_many} a limit before any forced trade.": "新持仓在每个情景下的亏损，已计入今天的成本。做任何被迫交易之前，有 {broken} 个情景会超限。",
    "Solve this week yourself": "自己来解这一周",
    "**The advice of the tree**": "**情景树的建议**",
    "Money, multiples of the NAV": "资金，NAV 的倍数",
    "Weight in the forecast": "在预测中的权重",
    "The leverage cap that follows from it is **{cap}**.": "由此得到的杠杆上限是 **{cap}**。",
    """
*Nobody knows next week. Where do the possible weeks of the models come from, and how likely is each one?*
""": "*没人知道下周会怎样。那模型里那些“可能的下周”从哪里来，每一个的可能性又有多大？*",
    """
A **scenario** is one complete possible week: a return for each of the 30 instruments, and a number that says
how much markets become nervous. The study does not invent a probability law. It takes real past weeks and
adapts them to today: this is *filtered historical simulation* [@BaroneAdesi1999].
""": "一个**情景**（scenario）就是完整的一周：30 个品种各有一个收益，再加一个表示市场紧张程度上升多少的数。研究没有假设某种概率分布，而是拿真实的历史周，按今天的情况做调整，这叫 *filtered historical simulation*（FHS）[@BaroneAdesi1999]。",
    "1. Take a past week": "1. 取一个历史周",
    "Six days in a row: one between decision and trade, then five of holding. All 30 instruments together, so their real links are kept.": "连续六天：第一天是从决策到交易，之后五天是持有。30 个品种一起取，所以它们之间真实的联动关系得以保留。",
    "2. Rescale it": "2. 调整幅度",
    "Divide each return by the volatility of its time, multiply by the volatility of today, and let it react day by day.": "每个收益先除以当时的波动率，再乘以今天的波动率，然后让波动率逐日变化。",
    "3. Weight it": "3. 加权",
    "A past week counts more when the VIX was then close to its value of today.": "当时的 VIX 越接近今天，这个历史周的权重越大。",
    "4. Move the center": "4. 移动中心",
    "Shift all scenarios so that their mean is the forecast α. The past gives the spread, the forecast gives the center.": "把所有情景整体平移，让均值等于预测 α。历史决定分散程度，预测决定中心。",
    "5. Draw a sample": "5. 抽样",
    "The models use a few hundred scenarios drawn from this pool.": "模型使用从这个情景池里抽出的几百个情景。",
    r"""
Let $e_{i,d}=r_{i,d}/\varsigma_{i,d}$ be the return of instrument $i$ on a past day $d$ in units of its
volatility at that time. The scenario starts from today's volatility, $\varsigma^{(1)}_i=\varsigma_{i,t+1}$,
and runs through six days, $j=1,\dots,6$:
""": r"设 $e_{i,d}=r_{i,d}/\varsigma_{i,d}$ 为品种 $i$ 在历史某天 $d$ 的收益，以当时的波动率为单位。情景从今天的波动率 $\varsigma^{(1)}_i=\varsigma_{i,t+1}$ 出发，走完六天，$j=1,\dots,6$：",
    r"""
The first line gives the past day the size of today. The second line updates the volatility with that return,
with the same rule as in the forecast ($\phi$ = «phi»): one bad day makes the next days larger, as in real
crises. The return of the week is made of days 2 to 6, $r_{d,i}=\prod_{j=2}^6(1+r^{(j)}_i)-1$, because the
trade takes place one day after the decision.

The **volatility multiplier** $\sigma_d$ says how much the volatility of the 30 instruments has grown at the
end of the week (1 = unchanged, at most «multiplier_cap»). It matters because the limits count each position
by its volatility.
""": r"""第一行把历史某天的幅度换成今天的幅度。第二行用这个收益更新波动率，规则和预测时一样（$\phi$ = «phi»）：某天跌得厉害，后面几天的波动也会变大，和真实的危机一样。一周的收益由第 2 到第 6 天组成，$r_{d,i}=\prod_{j=2}^6(1+r^{(j)}_i)-1$，因为交易在决策后一天才成交。

**波动率倍数** $\sigma_d$ 表示到周末时，30 个品种的波动率涨了多少（1 = 不变，最多 «multiplier_cap»）。它很重要，因为限额是按波动率给仓位加权的。""",
    r"""
$\chi$ is the logarithm of the VIX. The first factor compares the VIX of the past day with that of today; $b$
says how close it must be. The second one lets old weeks fade; $\tau$ is the age in days at which a week
counts half [@Bertsimas2020; @Kannan2025].
""": r"$\chi$ 是 VIX 的对数。第一个因子比较历史那天和今天的 VIX，$b$ 决定要多接近才算数。第二个因子让久远的周慢慢淡出，$\tau$ 是权重减半所需的天数 [@Bertsimas2020; @Kannan2025]。",
    r"""
Validation chose $b$ = 0.15 and $\tau=\infty$: no fading. This pair gave the most accurate forecasts of the
5% VaR of the book of B1. The choice is weak: the «pairs» pairs tried are within «pairs_apart» of each other,
and even the chosen one is too calm, because «misses» of the weeks, not 5%, were worse than its 5% VaR.
""": r"验证期选出的是 $b$ = 0.15 和 $\tau=\infty$，也就是不淡出。这一组对 B1 持仓的 5% VaR 预测得最准。但这个选择的依据不强：试过的 «pairs» 组相差都在 «pairs_apart» 以内，而且连选中的这组也偏乐观，因为实际上有 «misses» 的周亏得比 5% VaR 更多，而不是 5%。",
    r"""
Without this step an optimizer would trade the past average instead of the forecast. On the 24 stored dates
the weighted mean of the past weeks is «history_mean» bp per instrument on average, and up to «history_max»
bp, while the forecasts are about «forecast_mean» bp. So every scenario is moved by the same amount:
$r_{s,i}\leftarrow r_{s,i}-\bar r_i+\alpha_i$.
""": r"没有这一步，优化器交易的就是历史均值，而不是预测。在保存的 24 个日期上，历史周的加权均值平均每个品种 «history_mean» bp，最高到 «history_max» bp，而预测只有大约 «forecast_mean» bp。所以每个情景都平移同样的量：$r_{s,i}\leftarrow r_{s,i}-\bar r_i+\alpha_i$。",
    r"""
The pool grows from «pool_first» scenarios in January 2013 to «pool_last» at the end of 2019. The models draw
$N$ of them, with replacement, and give each one the probability $1/N$. This is the *sample average
approximation* [@Shapiro2021, chapter 5]. In the **mean-matched** sample, the draws are moved once more so
that their mean is exactly $\alpha$: the sample then has no error in the mean, which is where a linear
objective is most fragile. That is why $N$ = «n» was enough for the two-stage models. Every draw has a fixed
seed, made from the date, the experiment and the number of the draw, so a run can be repeated exactly.
""": r"情景池从 2013 年 1 月的 «pool_first» 个增加到 2019 年底的 «pool_last» 个。模型有放回地抽取 $N$ 个，每个概率 $1/N$，这就是 *sample average approximation*（SAA）[@Shapiro2021, chapter 5]。在**均值匹配**（mean-matched）的样本里，抽出的情景会再平移一次，让均值恰好等于 $\alpha$。这样样本均值就没有误差，而均值误差正是线性目标最怕的地方。所以对两阶段模型来说，$N$ = «n» 就够了。每次抽样都有固定的随机种子，由日期、实验和抽样编号决定，因此每次运行都能完全重现。",
    """
**What scenarios cannot do.** They hold no week worse than the past ones, rescaled. They treat the forecast as
if it were known. And a sample of «n» weeks has only five in its worst 5%: this is why SP-CVaR depends on the
draw.
""": "**情景做不到的事。** 它不包含比历史（调整幅度后）更糟的一周。它把预测当成已知。而且 «n» 个情景里，最差的 5% 只有五个，所以 SP-CVaR 的结果会受抽样影响。",
    "Rescaling a past week": "调整历史周的幅度",
    "Weighting it": "给历史周加权",
    "VIX today": "今天的 VIX",
    "vix": "VIX",
    "VIX on the past day (log scale)": "历史那天的 VIX（对数刻度）",
    "weight, 1 = same VIX as today": "权重，1 = 和今天的 VIX 相同",
    "What a past week counts when the VIX is {vix} today": "今天的 VIX 为 {vix} 时，历史周各占多少权重",
    "The narrower the curve, the more the models listen only to weeks that looked like this one. The study uses b = 0.15.": "曲线越窄，模型就越只看和本周相似的历史周。研究用的是 b = 0.15。",
    "Moving the center": "移动中心",
    "Drawing a sample": "抽取样本",
    "the six days": "六天的路径",
    "the weights": "权重",
    "the sample": "抽样",
    "series": "系列",
    "return over cash in one week": "一周内超出现金的收益",
    "Weekly return": "周收益",
    "Scenario": "情景",
    "One hundred possible weeks for four instruments, on two dates": "四个品种在两个日期上的一百种可能",
    "One dot is one scenario. ES=F: S&P 500 future; ZN=F: 10-year Treasury future; GLD: gold; USO: oil. On the stress date the standard deviation of the S&P 500 future is {stress_sd} per week instead of {calm_sd}. Gold keeps one very bad week in its calm sample: a past shock, rescaled.": "一个点是一个情景。ES=F：标普 500 期货；ZN=F：10 年期国债期货；GLD：黄金；USO：原油。在压力日，标普 500 期货每周的标准差是 {stress_sd}，平静日是 {calm_sd}。黄金在平静日的样本里也有一个很糟的周：那是一次历史冲击，已按今天的幅度调整。",
}
