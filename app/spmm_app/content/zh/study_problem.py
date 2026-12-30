"""The study: overview, problem, data, signals."""

TEXTS = {
    """
*What does the fund trade, where do the data come from, and which years were used for what?*
""": "*基金交易什么？数据从哪里来？哪些年份用来做什么？*",
    "US sector ETFs (9)": "美国行业 ETF（9 只）",
    "full value": "全额",
    "total return, with dividends, minus the bill rate": "含分红的总收益，减去短期国债利率",
    "Country ETFs (9)": "国家 ETF（9 只）",
    "the same; the currency is not hedged": "同上，不对冲汇率",
    "Commodity ETFs (6)": "商品 ETF（6 只）",
    "the same, after the fee of the fund": "同上，已扣除基金管理费",
    "Stock index futures (2)": "股指期货（2 只）",
    "margin only": "只需保证金",
    "change of the price": "价格变动",
    "US Treasury futures (4)": "美国国债期货（4 只）",
    """
- **Prices, dividends, volumes and the VIX**: Yahoo Finance [@YahooFinance].
- **Treasury-bill rate**: data library of Kenneth French [@FrenchLibrary], the monthly file: the daily one is
  rounded to 0.01% per day, which is far too coarse for a rate.
- **Bond yields**: the zero-coupon curve of the Federal Reserve [@Gurkaynak2007], used by one trading rule.

The files are frozen with a list of hashes; a script downloads them again. This site shows results and the
inputs of 24 weekly decisions. It holds no price, return or volume history: Yahoo's terms do not allow
publishing it.

**Futures need care.** The series jumps on the day when a contract is replaced by the next one, four times a
year. That jump is not a gain. The study replaces the return of the two affected days by one built from a
similar instrument.
""": """- **价格、分红、成交量和 VIX**：Yahoo Finance [@YahooFinance]。
- **短期国债利率**：Kenneth French 的数据库 [@FrenchLibrary]，用的是月度文件。日度文件四舍五入到每天 0.01%，对利率来说太粗了。
- **债券收益率**：美联储的零息曲线 [@Gurkaynak2007]，只有一条交易规则用到它。

数据文件已经冻结，并记录了每个文件的 hash，也可以用脚本重新下载。本站只展示结果和 24 个每周决策的输入，不包含任何价格、收益或成交量的历史数据，因为 Yahoo 的条款不允许公开这些数据。

**期货要特别小心。** 一年有四次，旧合约换成新合约，价格序列当天会跳一下。这个跳动不是收益。研究把受影响的那两天的收益，换成用相近品种算出来的收益。""",
    """
- **Chosen today.** The 30 instruments were chosen in 2026. Funds that were closed before are missing, which
  can flatter every result.
- **Two contract changes were missed** by the repair, on the 10- and 30-year Treasury futures («missed_when»).
  They are false losses of «missed_day» in one day, and cost B2, SP and CC «missed_cost» of the NAV in
  validation. The order of the methods by Sharpe ratio stays the same without them. In the test, one doubtful
  price of the 2-year future («doubtful_when») may have cost «doubtful_cost».
- **Constants set by hand.** Spreads, margins and fees are not quotes of the day. Some of them, such as the
  margins of the futures, were written from memory and not all of them are checked against a source.
- **Closes at different hours.** Funds and futures do not close at the same minute, but the study trades both
  at their close.
""": """- **品种是事后选的。** 30 个品种是 2026 年选的，之前已经清盘的基金不在里面，所以所有结果都可能偏好看。
- **有两次换月没有修正到**，出现在 10 年期和 30 年期国债期货上（«missed_when»）。这是假的亏损，单日 «missed_day»，在验证期让 B2、SP 和 CC 少赚了 NAV 的 «missed_cost»。去掉它们，各方法的 Sharpe 排名不变。测试期里，2 年期国债期货有一个可疑的价格（«doubtful_when»），可能造成了 «doubtful_cost» 的损失。
- **常数是人工设定的。** 价差、保证金和费用都不是当天的报价。其中有些（比如期货保证金）是凭记忆写的，没有全部和来源核对过。
- **收盘时间不同。** 基金和期货不在同一分钟收盘，但研究假设两者都按各自的收盘价成交。""",
    "Monday to Wednesday": "周一到周三",
    "The last trading day of the three is the *decision day*. After its close, everything known is used, and nothing later.": "三天里的最后一个交易日是*决策日*。收盘后，用当时已知的全部信息做决定，不用任何之后的信息。",
    "Next trading day": "下一个交易日",
    "The trades are made at the close, and their full cost is paid.": "按收盘价成交，并付清全部成本。",
    "The days after": "之后几天",
    "The book is held. Gains, interest, fees on short positions and the change of futures contracts are booked every day.": "持有组合。盈亏、利息、做空费用和期货换月，每天都记账。",
    "One week later": "一周之后",
    "The market has moved the book. If a limit is now broken, the next decision must repair it.": "市场变了，持仓也跟着变了。如果有限额被突破，下一次决策必须修复。",
    """
- **Burn-in**: the first estimates of volatility, correlation and skill of the trading rules. No backtest.
- **Validation**: the settings of every method were chosen here. Its results are *in-sample*.
- **Test**: kept aside until everything was frozen, then used to judge.

A *stress* week is one in which the VIX is «vix_stress» or more on the decision day. Validation has only
«stress_v» of them in «weeks» weeks, the test «stress_t» in «weeks_t». The years used to choose the settings
were unusually calm: keep it in mind when reading the results.

The experiments and the lab use 24 weeks of the validation: 12 calm ones and the 12 with the highest VIX, all
called *stress*. The twelfth, 30 September 2015, had a VIX of «vix_last», just below the line.
""": """- **预热期**：第一次估计波动率、相关性和交易规则的能力，不做回测。
- **验证期**：每种方法的参数都在这里选，所以结果是*样本内*的。
- **测试期**：先放着不动，等一切都冻结以后才用来评判。

如果决策日的 VIX 达到 «vix_stress» 或更高，这一周就叫*压力*周。验证期的 «weeks» 周里只有 «stress_v» 周，测试期的 «weeks_t» 周里有 «stress_t» 周。用来选参数的那几年特别平静，看结果时要记住这一点。

实验和实验室用的是验证期里的 24 周：12 个平静周，加上 VIX 最高的 12 周，后者统称为*压力*周。其中第十二个是 2015年9月30日，VIX 为 «vix_last»，刚好低于这条线。""",
    "validation": "验证期",
    "test": "测试期",
    "stress": "压力",
    "Data and universe": "数据与投资范围",
    "Thirty instruments": "三十个品种",
    "Group": "类别",
    "Cash needed": "占用资金",
    "Return used": "使用的收益",
    "ticker": "代码",
    "Symbol": "代码",
    "Symbol of Yahoo Finance": "Yahoo Finance 上的代码",
    "Type": "类型",
    "Currency": "货币",
    "Currency of the risk: limits apply to each foreign currency": "风险对应的货币：每种外币都有限额",
    "Trading rules": "交易规则",
    "The sleeves that give this instrument a score": "哪些 sleeve 会给这个品种打分",
    "Data since": "数据起始",
    "The list of the 30 instruments": "30 个品种的清单",
    "Sources": "数据来源",
    "##### What is weak in these data": "##### 这些数据的弱点",
    "One week": "一周的流程",
    "Three periods": "三个时期",
    "What each period was used for": "每个时期的用途",
    "Red: stress weeks of validation and test. The burn-in years hold stress weeks too (2008, 2011); they are not drawn, because no backtest was run on them.": "红色：验证期和测试期的压力周。预热期也有压力周（2008、2011 年），但那几年没有做回测，所以没有画出来。",
    "the prepared data and the lock on the test years": "数据整理，以及测试期的锁",
    "the decision days": "决策日",
    "the repair of the futures": "期货数据的修正",
    """
Can **stochastic programming** help a leveraged fund that rebalances every week? The study builds seven
methods that turn the same forecasts into a portfolio, from a simple rule to a multistage stochastic
program, and compares them in a backtest with trading costs, risk limits and forced sales.
""": "一个每周调仓的杠杆基金，能不能从**随机规划**（stochastic programming）中得到帮助？本研究用同样的预测，做了七种构建组合的方法，从一条简单规则到多阶段随机规划，再放进同一个回测里比较，交易成本、风险限额和被迫卖出都算在内。",
    "Instruments": "品种",
    "Decisions": "决策",
    "weekly": "每周一次",
    "Risk limits": "风险限额",
    "Do many possible weeks give a better portfolio than the average week?": "考虑很多种可能的下周，会比只看平均的一周更好吗？",
    "Not when the model looks at the average gain only. The value of the stochastic solution (VSS) is above 0.01 bp in only «SP.vss_share» of the weeks, and SP and B2 hold almost the same books. With a price on large losses (CVaR), ignoring the spread of the outcomes costs «SP-CVaR.vss_lam» bp per week in the model's own objective.": "如果模型只关心平均收益，并不会。只有 «SP.vss_share» 的周里，随机解的价值（VSS）超过 0.01 bp，SP 和 B2 的持仓几乎一样。一旦给大额亏损加上价格（CVaR），忽略结果的分散程度，按模型自己的目标函数算，每周要付出 «SP-CVaR.vss_lam» bp 的代价。",
    "Which way of controlling risk works?": "哪种控制风险的方式有效？",
    "The chance constraint (CC) started «CC.above_t» of the test weeks above a limit, against «B2.above_t» for the mean-value model. But the variance penalty of B3, a much simpler model, did the same («B3.above_t»). The CVaR penalty decides whether to open a book, not how large it is.": "测试期里，机会约束模型（CC）只有 «CC.above_t» 的周在开始时超限，均值模型是 «B2.above_t»。但 B3 简单得多，只靠方差惩罚就做到了同样的效果（«B3.above_t»）。CVaR 惩罚决定的是要不要开仓，而不是仓位多大。",
    "Does planning several weeks ahead help?": "提前规划几周有用吗？",
    "Not reliably. The multistage advice added risk and costs, and its result depended on the random draw. As for the algorithms: SDDP converged on every tree, progressive hedging did not.": "不可靠。多阶段模型的建议增加了风险和成本，结果还取决于随机抽样。算法方面，SDDP 在每棵树上都收敛了，progressive hedging 没有。",
    "Do these models do better than simple methods, after costs?": "扣除成本后，这些模型比简单方法更好吗？",
    "Not clearly. In the test CC earned «CC.ret_t» per year against «B3.ret_t» for B3 and «cash_t» for cash, but it had been behind B3 in validation, and the difference is within noise.": "看不出明显优势。测试期里 CC 每年赚 «CC.ret_t»，B3 是 «B3.ret_t»，现金是 «cash_t»。但在验证期 CC 落后于 B3，而且两者的差距没有超出噪声。",
    "The study": "研究介绍",
    "The problem, the data, and each method explained in twelve steps: objective, constraints, scenarios, how it is solved, a real decision, what it gave.": "问题、数据，以及每种方法的十二步讲解：目标函数、约束、情景、怎么求解、一个真实决策、得到了什么。",
    "The seven methods": "七种方法",
    "How the study was run": "研究是怎么做的",
    "Real-world use": "实际应用",
    "Results": "回测结果",
    "The saved results of the study: performance, costs, risk and limits, books, the value of stochastic programming, the algorithms, and how far the ranking can be trusted.": "研究保存的结果：业绩、成本、风险与限额、持仓、随机规划的价值、算法，以及排名有多可信。",
    "Scoreboard": "总成绩",
    "Stochastic programming": "随机规划",
    "Reliability": "可信度",
    "Lab": "实验室",
    "The models of the study with your own settings: one real week, or a whole backtest if you have the market data. And the 18 backtests that the study ran with other settings.": "用你自己的参数运行研究里的模型：可以只看真实的一周，有市场数据的话也可以跑完整回测。另外还有研究用其他参数跑过的 18 个回测。",
    "Decision lab": "单周决策",
    "Saved variants": "已保存的变体",
    "Backtest lab": "回测实验",
    "Return, val.": "收益（验证期）",
    "Net return per year, 2013–2019, after all trading costs": "2013–2019 年的年化净收益，已扣除全部交易成本",
    "Return, test": "收益（测试期）",
    "Net return per year, 2020–2026, after all trading costs": "2020–2026 年的年化净收益，已扣除全部交易成本",
    "Sharpe, val.": "Sharpe（验证期）",
    "Mean weekly return over cash divided by its deviation, per year": "超出现金的周收益均值除以标准差，年化",
    "Sharpe, test": "Sharpe（测试期）",
    "The same on the test years": "同样的指标，用测试期计算",
    "Above a limit, test": "超限（测试期）",
    "Share of the test weeks that start above a risk limit": "测试期里，开始时就超过风险限额的周所占比例",
    "**In four sentences.** The forecasts are weak, and no model repairs a weak forecast. Many scenarios are worth more than their average only when the objective or the constraints react to the spread of the outcomes. Methods that look at the risk of next week need far fewer forced sales, but a covariance matrix does this as well as scenarios. After costs, no method is clearly ahead: the study counts this as a valid answer.": "**四句话总结。** 预测很弱，没有哪个模型能把弱预测变强。只有当目标函数或约束对结果的分散程度有反应时，多情景才比平均情景更有价值。关注下周风险的方法，被迫卖出的情况少得多，不过这一点用协方差矩阵也能做到，不一定需要情景。扣除成本后，没有哪种方法明显领先：本研究认为这也是一个有效的答案。",
    "Four questions, four answers": "四个问题，四个答案",
    "The seven methods side by side": "七种方法对比",
    "Settings were chosen on 2013–2019 (*validation*) and frozen before the *test* years were used. Cash earned «cash_v» and «cash_t» per year.": "参数用 2013–2019 年（*验证期*）选出，在使用*测试期*之前就已冻结。同期现金的年收益为 «cash_v» 和 «cash_t»。",
    "Where to go": "接下来看什么",
    """
*Why does the way a fund looks at next week matter, when nobody can predict it?*
""": "*既然没人能预测下周，为什么基金怎样看待下周还很重要？*",
    r"""
A fund of \$100 million holds 30 instruments: US sector, country and commodity funds bought on the stock
exchange (ETFs), and futures on two stock indexes and four US Treasury bonds. Five trading rules, called
*sleeves*, say which instruments look attractive. Once a week, after the market closes, the fund decides
what to buy and sell. The result is one combined portfolio: the *book*.

Futures need little cash, so the book can be larger than the fund (*leverage*). That is useful and
dangerous: a loss counts several times. So the fund obeys 24 risk limits, and it pays a cost on every trade.
""": """一只 1 亿美元的基金持有 30 个品种：在交易所买卖的美国行业、国家和商品基金（ETF），以及两个股指期货和四个美国国债期货。五条交易规则（叫作 *sleeve*）负责判断哪些品种有吸引力。每周一次，收盘以后，基金决定买什么、卖什么。最后得到一个合并的组合，也就是*持仓*（book）。

期货占用的现金很少，所以持仓可以比基金本身更大，这就是*杠杆*。它有用，也危险：亏损会被放大好几倍。所以基金要遵守 24 个风险限额，每笔交易也都要付成本。""",
    """
Suppose the positions are worth **3 times** the fund, and the limit is 4 times.
""": "假设仓位的总价值是基金的 **3 倍**，上限是 4 倍。",
    "Today": "今天",
    "Positions of 3 for a fund of 1. The limit is 4: all is well.": "基金是 1，仓位是 3，上限是 4，一切正常。",
    "The market falls by 10%": "市场下跌 10%",
    "The loss is 0.3. The positions are now worth 2.7 and the fund 0.7: almost 3.9 times.": "亏损 0.3。现在仓位值 2.7，基金值 0.7，杠杆接近 3.9 倍。",
    "Markets become twice as nervous": "市场紧张程度翻倍",
    "The limit counts each position by its volatility, so only about 2 times is now allowed.": "限额按波动率给仓位加权，所以现在只允许大约 2 倍。",
    "The fund must sell": "基金必须卖出",
    "About half of its positions, in a nervous market, where selling costs more.": "要卖掉大约一半的仓位，而且是在紧张的市场里，卖出成本更高。",
    """
A model that looks at the *average* week never sees this. The average week is calm: it asks for no sale and
costs nothing. Forced sales of this kind have hurt real funds, and they hit many funds at the same time
[@Brunnermeier2009; @Khandani2011].
""": "只看*平均*一周的模型永远看不到这种情况。平均的一周很平静：不用卖，也没有成本。这类被迫卖出伤害过真实的基金，而且往往同时打击很多基金 [@Brunnermeier2009; @Khandani2011]。",
    "Use the average": "用平均值",
    "B2, and B3 with a variance": "B2，以及加上方差的 B3",
    "Replace the unknown week by its mean. Simple and fast, but blind to the bad weeks. B3 adds one number for the spread: the variance [@Markowitz1952].": "把未知的一周换成它的均值。简单、快，但看不到坏的情况。B3 多加了一个描述分散程度的数：方差 [@Markowitz1952]。",
    "Bound a probability": "限制概率",
    "Accept that something can go wrong, but rarely: the probability that a limit breaks must stay below a small number ε. This is a *chance constraint* [@Charnes1959].": "接受出问题的可能，但要很少发生：突破限额的概率必须低于一个很小的数 ε。这就是 *chance constraint*（机会约束）[@Charnes1959]。",
    "Plan the correction": "规划补救",
    "SP, SP-CVaR": "SP、SP-CVaR",
    "Decide today, see the week, then correct at a cost. Today's decision counts the cost of the corrections. The later decision is called *recourse* [@Dantzig1955].": "今天做决定，看到这一周的结果，再付出成本去补救。今天的决定会把补救成本算进去。后面的决定叫作 *recourse*（补救决策）[@Dantzig1955]。",
    "Plan several corrections": "规划多次补救",
    "The same over several weeks, on a tree of possible futures. Each decision uses only what is known at its date [@Birge2011, section 3.4].": "同样的思路，扩展到好几周，用一棵由各种可能的未来组成的树来表示。每次决定只用当时已知的信息 [@Birge2011, section 3.4]。",
    """
1. Do many possible next weeks give a better portfolio than the average week? The *value of the stochastic
   solution* (VSS) measures it on «weeks» weeks.
2. Which way of controlling risk works: a cap on a probability, a price on the largest losses (CVaR), or
   planned forced trades?
3. Does planning several weeks ahead help, and which algorithm solves such a model?
4. After all costs, do these models do better than simple methods?

The study does not invent new trading rules, and it accepts "no" as an answer. Stochastic programming has a
long record in insurance and asset allocation [@Carino1994; @Dantzig1993], and it has been used for leveraged
portfolios [@Valladao2018]. The report found no published model that combines several trading rules in one
leveraged book and treats forced selling as recourse.
""": """1. 考虑很多种可能的下周，会比只看平均的一周更好吗？用*随机解的价值*（VSS）在 «weeks» 周上衡量。
2. 哪种控制风险的方式有效：限制概率、给最大的亏损定价（CVaR），还是提前规划被迫交易？
3. 提前规划几周有用吗？哪种算法能解这样的模型？
4. 扣除全部成本后，这些模型比简单方法更好吗？

本研究没有发明新的交易规则，也接受“没有用”这样的答案。随机规划在保险和资产配置中早有应用 [@Carino1994; @Dantzig1993]，也用于过杠杆组合 [@Valladao2018]。报告没有找到已发表的模型，能把多条交易规则合成一个杠杆持仓，并把被迫卖出当作 recourse 来处理。""",
    "Problem": "研究问题",
    "The decision": "要做的决定",
    "A small example": "一个小例子",
    "Four ways to face an unknown week": "面对未知一周的四种办法",
    "The four questions of the study": "研究的四个问题",
    "one weekly decision, for every method": "每种方法的单周决策",
    "the week of the backtest": "回测中的一周",
    """
*How do five trading rules become one number per instrument: the return expected over the next week?*
""": "*五条交易规则怎样变成每个品种的一个数，也就是下周的预期收益？*",
    r"""
The variance of the daily excess return $r_{i,d}$ is updated every day,
$\varsigma^2_{i,d}=\phi\,\varsigma^2_{i,d-1} +(1-\phi)\,r^2_{i,d-1}$ with $\phi$ = «phi»: a day counts
a little less with every day that passes. The forecast for a week of five trading days is
""": r"日超额收益 $r_{i,d}$ 的方差每天更新：$\varsigma^2_{i,d}=\phi\,\varsigma^2_{i,d-1} +(1-\phi)\,r^2_{i,d-1}$，其中 $\phi$ = «phi»，也就是说，越早的日子权重越小。一周按五个交易日算，波动率预测是",
    r"""
$\sqrt5$ turns a day into a week. The last two terms are a floor: half of the usual volatility of the
instrument ($\mathrm{med}$ is the median of its past values), and 1% per year. Without it, a very quiet month
would make a position huge.
""": r"$\sqrt5$ 把一天换算成一周。后两项是下限：该品种平时波动率的一半（$\mathrm{med}$ 是历史值的中位数），以及每年 1%。没有下限的话，一个特别平静的月份会让仓位变得巨大。",
    "holds everything long, with the same share of risk for shares, bonds and commodities": "全部做多，股票、债券和商品各占同样的风险",
    "buys what rose over the last 1, 3 and 12 months and sells what fell": "买入过去 1、3、12 个月上涨的，卖出下跌的",
    "buys what earns most if prices do not move: dividends, yields, the cost of holding futures": "买入价格不动时赚得最多的：看分红、收益率和持有期货的成本",
    "prefers stock markets with recent gains after four weak years": "偏好四年表现差、但最近上涨的国家股市",
    "buys the US sectors that rose most over 6 and 12 months": "买入过去 6 个月和 12 个月涨得最多的美国行业",
    """
Each rule (*sleeve*) $k$ gives each instrument a score $Z^k_{i,t}$ between −2 and 2: positive to buy, negative
to sell, 0 for no opinion.
""": "每条规则（*sleeve*）$k$ 给每个品种打一个分 $Z^k_{i,t}$，范围是 −2 到 2：正数表示买，负数表示卖，0 表示没有看法。",
    """
The *information coefficient* (IC) says how much a score has been worth. It is the slope of a regression of
past weekly returns, divided by their forecast volatility, on past scores:
""": "*Information coefficient*（IC）衡量这个分数过去有多大用处。它是一个回归的斜率：用历史周收益（除以当时预测的波动率）对历史分数做回归：",
    """
An IC of 0.03 means that a score of 1 was followed, on average, by a gain of 0.03 weekly standard deviations.
The history of one rule is short and noisy, so the second line pulls each IC toward the average of the five;
the rule's own past weighs more than this average only after «prior_weeks» weeks. A negative IC becomes zero:
a rule that failed is ignored, not traded in reverse. Only weeks that are finished on the decision day are
used.
""": "IC 为 0.03 的意思是：分数为 1 时，之后平均赚 0.03 个周标准差。单条规则的历史很短，噪声也大，所以第二行把每个 IC 往五条规则的平均值上拉。要过 «prior_weeks» 周，规则自己的历史才比平均值更有分量。负的 IC 会变成零：失效的规则直接忽略，不会反过来交易。只使用决策日之前已经结束的周。",
    "The rule *alpha is volatility times IC times score* [@Grinold1994] puts the pieces together:": "最后用 *alpha = 波动率 × IC × 分数* 这个公式 [@Grinold1994] 把它们合起来：",
    r"""
The score gives a direction, the IC turns it into a number of standard deviations, and $\hat\sigma$ turns
that into a return. $\vartheta$ = «theta», fixed in advance, cuts every forecast by half: the five rules
overlap, and their past results flatter them. The weights $q_{k,t}$ are 1, except in SP-MS, where the
multistage model chooses them.
""": r"分数给出方向，IC 把它变成多少个标准差，$\hat\sigma$ 再把它变成收益。$\vartheta$ = «theta» 是事先定好的，把所有预测砍掉一半，因为五条规则有重叠，历史表现也偏好看。权重 $q_{k,t}$ 都是 1，只有 SP-MS 例外，它的权重由多阶段模型决定。",
    """
The forecasts are weak: the whole expected gain of a book is a few percent of its weekly volatility. The table
shows each rule alone, scaled to a volatility of 10% per year. Before 2013, four of the five rules had a
positive Sharpe ratio before trading costs, and three after them. During validation, only BETA still had one
after costs. **Every method of this study must live with these forecasts, and treats them as known.**
""": "这些预测很弱：整个持仓的预期收益，只有每周波动率的百分之几。下表是每条规则单独运行的结果，波动率统一调到每年 10%。2013 年以前，扣除成本前有四条规则的 Sharpe 为正，扣除成本后有三条。到了验证期，扣除成本后只剩 BETA 还是正的。**本研究的每种方法都只能用这些预测，并且把它们当作已知。**",
    "period": "时期",
    "Years": "年数",
    "Sharpe before costs": "Sharpe（扣成本前）",
    "Sharpe after costs": "Sharpe（扣成本后）",
    "Costs, bp per year": "成本，bp/年",
    "IC at the end": "期末 IC",
    "Information coefficient at the end of the period": "该时期结束时的 information coefficient",
    "Signals and forecast": "信号与预测",
    "1. How much does an instrument move?": "1. 一个品种波动有多大？",
    "2. Five trading rules give scores": "2. 五条交易规则打分",
    "**{rule}**  \n{count} instruments": "**{rule}**  \n{count} 个品种",
    "3. What is a score worth?": "3. 一个分数值多少？",
    "4. The forecast": "4. 预测",
    "A worked example": "一个完整的例子",
    "How good are the forecasts?": "预测有多准？",
    "the IC and the forecast": "IC 和预测",
    "one of the five rules": "五条规则之一",
    "Score $Z^k$": "分数 $Z^k$",
    "**Sum: the forecast α**": "**合计：预测 α**",
    r"With a weekly volatility $\hat\sigma$ of {sigma}, the forecast says that {ticker} will earn {alpha} basis points {side} than cash over the week. That is {share} of its weekly volatility: tiny, which is why the way a method handles risk matters so much.": r"每周波动率 $\hat\sigma$ 是 {sigma}，预测认为 {ticker} 这一周会比现金{side} {alpha} 个基点，只有它每周波动率的 {share}。这个数非常小，所以一种方法怎样处理风险才这么重要。",
    "more": "多赚",
    "less": "少赚",
}
