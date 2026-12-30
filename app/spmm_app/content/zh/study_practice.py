"""The study: workflow, practice and what its pages share."""

TEXTS = {
    "Week of the real decision": "真实决策所在的周",
    "Where in the code": "对应的代码",
    """
*A fund wants to use one of these methods with real money. What does a week look like, what is missing here,
how should the results be read first, and when must the model be switched off?*
""": "*一个基金想用其中一种方法管理真钱。一周的工作是什么样的？这里还缺什么？该先怎样看结果？什么时候必须把模型关掉？*",
    """
A model of this kind is one tool in a chain. It takes forecasts, a risk model, costs and limits, and proposes
a book. People and other systems check the inputs before it, and the trades after it. The study covers steps 2
to 5 and step 9 below; the rest is what separates a backtest from a fund.
""": "这类模型只是整个链条里的一个工具。它接收预测、风险模型、成本和限额，给出一个建议的持仓。在它之前，有人和其他系统检查输入；在它之后，有人检查交易。本研究只覆盖下面的第 2 到第 5 步和第 9 步，其余部分正是回测和真实基金之间的差别。",
    "Check the data": "检查数据",
    "Data team": "数据团队",
    "Jumps, missing days and contract changes are repaired once, on frozen files (`data/panel.py`).": "跳价、缺失的日期和期货换月，在冻结的文件上一次性修正（`data/panel.py`）。",
    "Data bought with the date on which each value became known; prices of each futures contract; checks every day that stop the run when they fail.": "购买标明“何时可知”的数据；有每个期货合约的价格；每天自动检查，不通过就停止运行。",
    "Signals and risk model": "信号与风险模型",
    "Research": "研究",
    "Five sleeves, one forecast, volatilities and correlations (`signals.py`, `risk.py`).": "五个 sleeve、一个预测，加上波动率和相关性（`signals.py`、`risk.py`）。",
    "More and better signals: the forecast is the weak point of this study. A risk model with factors, tested on its own.": "更多、更好的信号：预测是本研究的弱点。再加一个因子风险模型，并单独测试它。",
    "Scenarios": "情景",
    "Research, risk": "研究、风控",
    "Past weeks rescaled to today (`scenarios.py`).": "把历史周按今天的情况调整（`scenarios.py`）。",
    "Scenarios written by the risk team: a crash, a jump of rates, a currency that breaks its peg. The past does not hold every bad week.": "由风控团队设计的情景：暴跌、利率跳升、某种货币脱钩。历史里并没有包含所有的坏情况。",
    "Optimization": "优化",
    "Portfolio manager": "基金经理",
    "One of the seven methods, solved in seconds (`models/`).": "七种方法中的一种，几秒钟解完（`models/`）。",
    "A time limit and a plan for the day when the solver fails: keep the old book and only reduce risk.": "设定时间上限，并为求解器失败的日子准备预案：保留旧持仓，只做降低风险的交易。",
    "Checks before trading": "交易前检查",
    "Risk, independent of the manager": "风控，独立于基金经理",
    "The 24 limits, inside the model (`limits.py`).": "24 个限额，写在模型里面（`limits.py`）。",
    "The same limits computed by another system, with the margins of the broker. Limits on the size of an order. Shares to borrow found before each short sale.": "用另一套系统重新计算同样的限额，保证金用经纪商的数字。限制单笔订单的大小。每次做空前先确认能借到券。",
    "Review": "人工复核",
    "Not covered.": "没有涉及。",
    "A person reads the largest trades and the reason for each one. A change by hand is allowed, written down, and its result is measured later.": "由人查看最大的几笔交易和各自的理由。允许人工修改，但要写下来，之后再衡量改得好不好。",
    "Execution": "执行",
    "Trading desk": "交易台",
    "One trade at the next close, with a cost formula (`costs.py`).": "下一次收盘时一笔成交，成本用公式计算（`costs.py`）。",
    "Orders cut into pieces over the day; futures moved to the next contract as one spread trade; each price compared with the price at the moment of the decision.": "把订单拆开，在一天里分批执行；期货换月用一笔价差交易完成；每个成交价都和决策时的价格比较。",
    "Reconciliation": "对账",
    "Operations": "运营",
    "Accounts that add up every day (`backtest.py`).": "每天都能对平的账（`backtest.py`）。",
    "Positions and cash compared with those of the broker every morning; daily payments on futures; margin calls.": "每天早上和经纪商核对仓位与现金；处理期货的每日结算和追加保证金。",
    "Attribution": "归因",
    "Gain by instrument, by sleeve and by cost (`metrics.py`).": "按品种、按 sleeve、按成本拆分收益（`metrics.py`）。",
    "Which part comes from the forecast, which from the risk model, which from costs: the parts to improve or to drop.": "分清哪些来自预测，哪些来自风险模型，哪些来自成本，从而知道该改进什么、该去掉什么。",
    "Monitoring": "监控",
    "Risk": "风控",
    "A log of every trial and a locked test period.": "每次尝试都有日志，测试期上锁。",
    "Alarms on the rules at the end of this page; a review of the model by people who did not build it; a new version only after the same tests.": "按本页末尾的规则设置警报；由没有参与开发的人审查模型；新版本要通过同样的测试才能上线。",
    """
Four statements to make before any money is at stake. Each number comes from the saved results or the report.

1. **No method is shown to earn more than cash.** «ratios_above» of the «ratios» Sharpe ratios is shown to be
   above zero at the 95% level. With seven years of weeks, the error of such a ratio is about «se_v»: a true
   ratio must be near «detect_v» to be told from zero in four cases out of five.
2. **The bottleneck is the forecast.** Every method treats it as known. The gain that it promises for a week
   is «gain_low» to «gain_high» of the weekly volatility of the book, while costs take «cost_low» to
   «cost_high» of the NAV per year. A better forecast, or fewer trades, would change more than a better
   optimizer.
3. **What holds in both periods.** SP behaves like B2, the model of the average week. The methods that look at
   the risk of next week (B3, CC, SP-CVaR, SP-MS) start fewer weeks above a limit: at most «calm_v» of the
   weeks in validation and «calm_t» in the test, against «rough_low_v» to «rough_high_v» and «rough_low_t» to
   «rough_high_t» for the others. Fewer forced sales are a real gain in control, although they save at most
   «forced_saving» bp per year here, because these markets are very liquid.
4. **What does not hold.** "CC is ahead" rests on two years, 2020 and 2025. In validation B3 was ahead of it.
   The p-value of its difference with B3 in the test is «p_cc_b3»; after the correction for «pairs_of_methods»
   pairs of methods, the smallest p-value of all is «p_smallest».
""": """在投入真钱之前，先说清四件事。每个数字都来自保存的结果或报告。

1. **没有证据表明哪种方法能赚得比现金多。** «ratios» 个 Sharpe 里，有几个能在 95% 水平上确认大于零？«ratios_above»。只有七年的周数据，这种比率的误差大约是 «se_v»，真实值要接近 «detect_v»，五次里才有四次能和零区分开。
2. **瓶颈在预测。** 每种方法都把预测当作已知。它承诺的一周收益，只有持仓周波动率的 «gain_low» 到 «gain_high»，而成本每年要吃掉 NAV 的 «cost_low» 到 «cost_high»。更好的预测，或者更少的交易，比更好的优化器更管用。
3. **两个时期都成立的结论。** SP 的表现和 B2（平均一周的模型）差不多。关注下周风险的方法（B3、CC、SP-CVaR、SP-MS）开始时超限的周更少：验证期最多 «calm_v»，测试期最多 «calm_t»；其他方法分别是 «rough_low_v» 到 «rough_high_v»，以及 «rough_low_t» 到 «rough_high_t»。被迫卖出更少，说明控制得更好，不过在这里每年最多只省 «forced_saving» bp，因为这些市场的流动性很好。
4. **不成立的结论。** “CC 领先”靠的是 2020 和 2025 这两年，在验证期 B3 排在它前面。测试期里 CC 和 B3 差异的 p-value 是 «p_cc_b3»。对 «pairs_of_methods» 对方法做校正之后，所有 p-value 里最小的是 «p_smallest»。""",
    "A few liquid instruments, weekly decisions": "品种少、流动性好、每周决策",
    "One covariance matrix, solved in an instant, easy to explain. Here it controls the risk as well as the stochastic models.": "只要一个协方差矩阵，瞬间解完，也容易解释。在本研究里，它控制风险的效果不输给随机规划模型。",
    "Limits that must hold with a stated probability": "限额必须以明确的概率得到遵守",
    "The language of a risk committee: *at most 1 week in 100*. Check the promise against what really happened: here a limit broke in «cc_broke_v» of the weeks in validation and in «cc_broke_t» of those of the test.": "这是风险委员会的语言：*100 周里最多 1 周*。要拿承诺和实际对照：这里超限的周，验证期是 «cc_broke_v»，测试期是 «cc_broke_t»。",
    "Selling is expensive: credit, small companies, property, private assets": "卖出很贵：信用债、小公司、房地产、私募资产",
    "SP or SP-CVaR": "SP 或 SP-CVaR",
    "Recourse is worth something when a correction later costs more than caution now. In this study corrections are cheap.": "如果事后补救比现在谨慎更贵，recourse 就有价值。在本研究里，补救很便宜。",
    "Payments due in the future: pensions, insurance, power or water reservoirs": "未来有要兑付的款项：养老金、保险，或者电力、水库调度",
    "A multistage model": "多阶段模型",
    "The decision of today changes what is possible in later periods. This is where such models have their record.": "今天的决定会改变以后能做什么。这类模型正是在这些领域做出了成绩。",
    "No forecast that pays for its costs": "没有能赚回成本的预测",
    "None": "没有",
    "No optimizer repairs this. The work to do is on the signals.": "优化器解决不了这个问题。该做的是改进信号。",
    """
For the fourth case, see @Carino1994 for an insurer, @Dantzig1993 for asset allocation and @Pereira1991 for
water reservoirs.
""": "关于第四种情况，保险公司的例子见 @Carino1994，资产配置见 @Dantzig1993，水库调度见 @Pereira1991。",
    """
**Before any capital**

- Run it again with costs two and three times as high, and with the real spreads and margins of a broker.
- Add stress weeks: 2008, 2011, and invented ones. Validation holds only a few.
- Try a larger fund: the trade caps shrink its book, and each dollar pays more impact: it grows with
  the square root of the trade.
- Trade on paper for some months. Compare each cost with the cost model, not the return with the backtest:
  costs can be measured in weeks, a return needs years.
- Start with a small part of the capital and a loss agreed in advance, then increase in steps.
""": """**投入资金之前**

- 把成本提高到两倍、三倍再跑一次，并换成经纪商的真实价差和保证金。
- 加入压力周：2008 年、2011 年，以及人为设计的。验证期里的压力周很少。
- 试试更大的基金规模：交易上限会压缩持仓，每一美元付出的市场冲击也更多，因为它随交易规模的平方根增长。
- 先模拟交易几个月。要比较的是每笔成本和成本模型，而不是收益和回测：成本几周就能衡量，收益要好几年。
- 从一小部分资金开始，事先约定可以承受的亏损，再一步步增加。""",
    "At once": "立刻停",
    "A data check fails, the solver does not finish, or the book of the broker differs from the book of the model. Keep the old book and only reduce risk.": "数据检查没通过，求解器没有解完，或者经纪商的持仓和模型的持仓对不上。保留旧持仓，只做降低风险的交易。",
    "Within weeks": "几周之内停",
    "Limits break, or losses exceed the VaR, far more often than promised: the scenarios are too calm. Or costs are more than twice those of the model.": "超限的次数，或者亏损超过 VaR 的次数，远比承诺的多：说明情景太乐观。或者实际成本超过模型的两倍。",
    "Agreed in advance": "事先约定",
    "The loss since the start reaches a level fixed before the start. The decision is then not taken in the middle of a crisis.": "从开始算起的亏损达到事先定好的水平。这样就不用在危机当中临时做决定。",
    """
A low Sharpe ratio over a few months is **not** on the list. Its error is several times larger than the ratio
itself, so it would stop a good model as often as a bad one. The reasons to stop are things that can be
measured quickly: data, limits, costs, losses.
""": "几个月的 Sharpe 偏低**不在**这张清单里。它的误差是它本身的好几倍，用它来判断，停掉好模型和停掉坏模型的机会差不多。真正该停的理由，是能很快衡量的东西：数据、限额、成本、亏损。",
    """
This page describes how such work is organized. It is not advice to invest, and the results of this study do
not support an investment.
""": "本页介绍的是这类工作怎样组织。它不是投资建议，本研究的结果也不支持任何投资。",
    "One week on a desk": "交易台的一周",
    "*In this study.* {study}": "*本研究里：* {study}",
    "*A firm adds.* {firm}": "*公司里还要：* {firm}",
    "How to read the results before any money": "投入真钱之前，怎样看这些结果",
    "Which kind of model for which problem?": "什么问题用什么模型？",
    "From a backtest to real trades": "从回测到真实交易",
    "When to switch the model off": "什么时候关掉模型",
    "Reliability: the evidence": "可信度：证据",
    "limits, computed outside the models": "在模型之外计算的限额",
    "costs, by part": "成本的各个部分",
    "gain by instrument and by sleeve": "按品种和按 sleeve 的收益",
    """
*What happens between a file of prices and a table of the report, and how can someone else repeat it?*
""": "*从价格文件到报告里的表格，中间发生了什么？别人怎样才能重做一遍？*",
    "1. Data": "1. 数据",
    "Download, check, repair the futures, build one table of daily returns. The test years are locked.": "下载、检查、修正期货，生成一张日收益表。测试期的数据上锁。",
    "2. Signals": "2. 信号",
    "Volatility, correlations, scores of the five sleeves, IC, forecast α.": "波动率、相关性、五个 sleeve 的分数、IC、预测 α。",
    "3. Scenarios": "3. 情景",
    "Rescaled past weeks, weights by VIX, center moved to α, sample.": "调整历史周的幅度，按 VIX 加权，把中心移到 α，再抽样。",
    "4. Decision": "4. 决策",
    "One of the seven methods turns this into a target book, inside the 24 limits.": "七种方法之一把这些变成目标持仓，并满足 24 个限额。",
    "5. Backtest": "5. 回测",
    "Trade one day later, pay all costs, keep the accounts every day.": "一天后成交，付清全部成本，每天记账。",
    "6. Evaluation": "6. 评估",
    "Measures, comparisons, checks of luck. The settings are chosen on validation only.": "计算指标、做比较、检查运气成分。参数只用验证期来选。",
    "7. Test and report": "7. 测试与报告",
    "Freeze, open the test years once, build tables and figures from the saved results.": "冻结，测试期只打开一次，用保存的结果生成表格和图。",
    """
Steps 2 to 5 are repeated for each week, and each step uses only data known on the decision day. A method is
one interchangeable piece of step 4: the seven of them receive the same object and return a book. A new method
can be added without touching the rest.
""": "第 2 到第 5 步每周重复，每一步只用决策日已知的数据。方法只是第 4 步里可以替换的一块：七种方法收到同样的对象，返回一个持仓。要加入新方法，不用改动其他部分。",
    "How should past weeks be weighted?": "历史周应该怎样加权？",
    "How many scenarios are enough?": "多少个情景才够？",
    "Which form of the chance constraint, exact or approximate?": "机会约束用哪种形式，精确的还是近似的？",
    "form of CC": "CC 的形式",
    "What weight for the CVaR?": "CVaR 的权重取多少？",
    "What are scenarios worth (VSS, EVPI)? And for a larger fund?": "情景值多少（VSS、EVPI）？基金更大时呢？",
    "Grids": "参数网格",
    "Settings of B3 and CC.": "B3 和 CC 的参数。",
    "How many weeks should the tree see?": "情景树要看几周？",
    "Which algorithm solves the tree? Does a new tree give the same decision?": "哪种算法来解这棵树？换一棵树，决策还一样吗？",
    "The seven methods on validation.": "七种方法在验证期的表现。",
    "Freeze": "冻结",
    "Settings and code are fixed.": "参数和代码固定下来。",
    "E4, test": "E4，测试期",
    "The seven methods on 2020–2026, once.": "七种方法在 2020–2026 年的表现，只跑一次。",
    "Checks": "检查",
    "Four other random draws; the algorithms without CVaR and with the published rule.": "另外四次随机抽样；不含 CVaR 的算法，以及按论文规则运行的算法。",
    "Report": "报告",
    "Tables, figures and quoted numbers from the saved files.": "用保存的文件生成表格、图和引用的数字。",
    """
- **116 automatic tests** check the formulas on cases that can be computed by hand: the farmer problem, a CVaR
  of five numbers, a day of accounting.
- **Fixed seeds.** Each random draw has a seed made from the date, the experiment and the number of the draw.
- **A fingerprint of the code** is saved with the settings. The test refuses to start if one character has
  changed.
""": """- **116 个自动测试**，用能手算的例子检查公式：农夫问题、五个数的 CVaR、一天的记账。
- **固定种子。** 每次随机抽样的种子都由日期、实验和抽样编号决定。
- **代码指纹**和参数一起保存。只要改动一个字符，测试期就拒绝启动。""",
    """
This app adds nothing to the results. A script reads the saved files of the study and writes a small
**bundle**: tables of results, the inputs of 24 decisions, and a list of fingerprints. The pages compute every
number they show from it. The app opens a page only if the fingerprints match, and its tests compare the
bundle with the tables of the report. The About page shows the version that is running, and can solve seven
saved decisions again on the spot.
""": "这个应用没有给结果增加任何东西。一个脚本读取研究保存的文件，写成一个小的 **bundle**：结果表、24 个决策的输入，以及一份指纹清单。页面上的每个数字都由它算出。只有指纹对得上，应用才会打开页面，而且有测试把 bundle 和报告里的表格逐一核对。“关于”页面会显示正在运行的版本，也可以当场重新求解七个保存的决策。",
    "Workflow": "工作流程",
    "From data to decision to report": "从数据到决策再到报告",
    "The experiments, in the order in which they ran": "实验，按运行顺序排列",
    " *Chooses* {chooses}.": " *用来选* {chooses}。",
    "Code": "编号",
    "Question": "问题",
    "Script": "脚本",
    "Repeating the study": "重做这项研究",
    "What protects the results from mistakes": "怎样防止结果出错",
    "From the study to this app": "从研究到这个应用",
    "what a method receives, and what it returns": "一种方法收到什么，返回什么",
    "the engine that prepares a week": "准备每周数据的引擎",
    "the log of the trials": "尝试的日志",
    """
The [repository](«repository») holds the code, the settings, the tables and the figures. It does not hold
the market data: their terms do not allow publishing them, so the notebook downloads them.

```bash
git clone «repository».git
cd IFT6512-Projet-Final
uv sync
uv run python -m ipykernel install --user --name spmm --display-name "Python 3.12 (spmm)"
uv run jupyter lab notebooks/run_project.ipynb
```

The notebook has a *quick* mode (about 4 minutes: does everything run?) and a *full* mode (about 2 hours:
every experiment, every setting chosen again). Each run writes to its own folder, so the submitted results are
never overwritten. A full run repeated on the same machine gave the same numbers, computing times apart.
""": """
[GitHub 仓库](«repository»)里有代码、参数、表格和图。市场数据不在里面，因为数据来源的条款不允许公开发布，所以由 notebook 自己下载。

```bash
git clone «repository».git
cd IFT6512-Projet-Final
uv sync
uv run python -m ipykernel install --user --name spmm --display-name "Python 3.12 (spmm)"
uv run jupyter lab notebooks/run_project.ipynb
```

notebook 有两种模式：*quick*（大约 4 分钟，检查是否一切都能运行）和 *full*（大约 2 小时，重做所有实验，重新选定所有参数）。每次运行都写到自己的文件夹，所以提交的结果不会被覆盖。在同一台机器上完整重跑一次，除了计算时间，数字全部相同。
""",
}
