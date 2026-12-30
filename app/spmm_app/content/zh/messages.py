"""Messages, errors and texts of rare cases."""

TEXTS = {
    "Cost per unit traded": "每单位交易的成本",
    "{method} holds nothing in that week: every scenario gives the same result.": "{method} 这一周是空仓：所有情景的结果都一样。",
    "- {what}: {place}": "- {what}：{place}",
    "{link} in `{path}`": "`{path}` 里的 {link}",
    "**How to read it.** {text}": "**怎么看。** {text}",
    "gross Sharpe": "扣除成本前的 Sharpe",
    "net Sharpe": "扣除成本后的 Sharpe",
    "cost bp/yr": "成本，每年 bp",
    "IC end": "期末 IC",
    "Bounds of SDDP": "SDDP 的上下界",
    "Long and short positions by asset class": "按资产类别的多头和空头仓位",
    "Leverage of SP-MS and the cap advised by its tree": "SP-MS 的杠杆和它的树建议的上限",
    "Wealth that the tree puts in each trading rule": "树投到每条交易规则的钱",
    "Weekly turnover, 13-week mean": "每周换手，13 周平均",
    "Choose at least one method.": "至少选一种方法。",
    "Value of $1": "$1 的价值",
    "Net weekly return": "周净收益",
    "B1 and B3 use no random numbers. Choose another method to see its draws.": "B1 和 B3 不使用随机数。选别的方法来看它的几次抽样。",
    "Risk-weighted leverage": "风险加权杠杆",
    "The methods chosen here never start a week above a limit in this period.": "这段时期里，选中的方法没有一周开始时超限。",
    "Only SP, SP-CVaR and SP-MS predict a VaR: choose one of them to see the check.": "只有 SP、SP-CVaR 和 SP-MS 会预测 VaR：选其中一个来看这项检查。",
    "Volatility, last 52 weeks": "波动率，过去 52 周",
    "{count} of the {total} intervals lie above zero: {which}.": "{total} 个区间里有 {count} 个整体高于零：{which}。",
    "Reported and real cost": "报告的代价和真实的代价",
    "Time to solve": "求解时间",
    "Leverage by CVaR weight": "不同 CVaR 权重下的杠杆",
    "Loss of each book in each scenario of the week.": "这一周每个持仓在每个情景下的亏损。",
    """
**A backtest needs the daily market history, which this site does not carry:** the data come from Yahoo
Finance, whose terms do not allow publishing them. There are two ways to use this page.
""": "**回测需要每日的市场历史数据，而这个网站没有提供：** 数据来自 Yahoo Finance，它的条款不允许公开发布。要使用本页，有两种办法。",
    """
**A backtest needs the daily market history, and it is not on this machine:** the data come from Yahoo
Finance, whose terms do not allow publishing them. There are two ways to use this page.
""": "**回测需要每日的市场历史数据，而这台机器上没有：** 数据来自 Yahoo Finance，它的条款不允许公开发布。要使用本页，有两种办法。",
    """
**On your machine.** Follow the README of the project: download the data, prepare them, then start the app.
""": "**在你自己的电脑上。** 按项目的 README 操作：下载数据，整理数据，然后启动应用。",
    """
**Here, with your own file.** If you have prepared the data on your machine, choose
`data/processed/panel.parquet` below.
""": "**在这里，用你自己的文件。** 如果你已经在自己的电脑上整理好数据，请在下面选择 `data/processed/panel.parquet`。",
    "The app runs inside your browser: the file is read there and is sent nowhere.": "应用在你的浏览器里运行：文件只在本地读取，不会发送到任何地方。",
    "The file is kept in the memory of this session only.": "文件只保存在这次访问的内存里。",
    "Without data, *Saved variants* shows the backtests that the study ran with other settings.": "没有数据时，*已保存的变体*页面可以看到研究用其他参数做过的回测。",
    "In a browser, CC runs with Form B, for your settings and for the reference: Form A would take minutes for a few weeks.": "在浏览器里，CC 用 Form B 运行，你的参数和作为对照的研究参数都一样：用 Form A，几周的回测就要好几分钟。",
    "The p-value: how often two settings of equal skill would differ by at least so much. It judges this comparison alone: after 20 settings, one p-value below 0.05 is expected without any difference in skill. The deflated Sharpe ratio is 1 minus the p-value of the ratio after counting every setting that was tried; below 0.95, luck is not excluded.": "p-value：如果两组参数能力相同，出现至少这么大差异的概率。它只针对这一次比较：试过 20 组参数后，就算能力完全相同，也预期会有一个 p-value 低于 0.05。Deflated Sharpe ratio 等于 1 减去“把试过的参数都算进去之后”的 p-value；低于 0.95，就不能排除运气。",
    "stopped after 60 seconds: a better book may exist": "60 秒后停止：可能还有更好的持仓",
    "integer program": "整数规划",
    "linear program": "线性规划",
    "Still above a limit after today's trades": "今天交易之后仍然超限",
    "The Sharpe ratio in units of its rule-of-thumb error": "Sharpe 除以它的近似误差",
    "backtests of one session of the lab, in-sample, not results of the study": "实验室中一次访问的回测，属于样本内，不是研究的结果",
    "Reading the market history…": "正在读取市场历史数据……",
    "Reading your file and rebuilding the signals…": "正在读取你的文件，并重新计算信号……",
    "This file cannot be used: {fault}.": "这个文件不能用：{fault}。",
    "Decision lab: one week, with your settings": "单周决策：用你的参数求解一周",
    "This would take about {expected} in a browser, more than the {allowed} that this page allows. Choose fewer methods or weeks, or run the app on your machine.": "在浏览器里大约需要 {expected}，超过了本页允许的 {allowed}。请减少方法或周数，或者在自己的电脑上运行应用。",
    "{count} minutes": "{count} 分钟",
    "Wealth so far": "目前的财富",
    "The backtest stopped after {done}. {fault}.": "回测在{done}后停止。{fault}。",
    "Cancelled after {done}. The run keeps its lines in the ledger.": "{done}后取消。这次运行的记录会保留。",
    "With the settings of the study, {methods} {en_give} weekly returns that differ from the saved run": "用研究的参数，{methods} 的周收益和保存的回测不一致",
    "{told} by up to {largest}. Prices downloaded on another day, or another processor for CC, can explain so little.": "{told}，最多相差 {largest}。数据下载的日子不同，或者 CC 换了处理器，都可能造成这么小的差别。",
    " by up to {largest}": "，最多相差 {largest}",
    "{told}{by}. That is no matter of rounding: do not trust the lab with these data.": "{told}{by}。这已经不是舍入误差了：不要相信用这份数据得到的结果。",
    "The same weekly returns as with the settings of the study": "周收益和研究的参数完全相同",
    "A Sharpe ratio of {yours} against {studys} with the settings of the study: a difference of {difference}, p-value {p}": "Sharpe 是 {yours}，研究的参数是 {studys}：相差 {difference}，p-value {p}",
    "For settings so alike, that is more than luck alone would give": "对这么相近的参数来说，这已经超出了单凭运气能得到的水平",
    "Luck is not excluded": "不能排除运气",
    "There is no gain over cash to explain": "收益没有超过现金，没什么可解释的",
    "**{method}.** {first}. This is setting {trial} of {here} in this session, after {study} backtests of the study: on a window of this length, the highest of {tried} settings without any skill would reach a ratio of about {by_luck} if they are as alike as those of the study, and {if_unrelated} if they have nothing in common. Deflated Sharpe ratio: {deflated}. {verdict}.": "**{method}。**{first}。这是这次访问的 {here} 组参数里的第 {trial} 组，而研究此前已经做过 {study} 次回测：在这么长的时间段里，{tried} 组毫无能力的参数，如果像研究里的那些一样彼此相近，最高的 Sharpe 会达到大约 {by_luck}；如果彼此毫不相干，会达到 {if_unrelated}。Deflated Sharpe ratio：{deflated}。{verdict}。",
    "{method}: {fault}": "{method}：{fault}",
    "Solving CC with Form A, an integer program: 10 to 60 seconds in a browser. The page does not answer meanwhile. Form B, under *Models*, is immediate.": "正在用 Form A 求解 CC，这是一个整数规划：在浏览器里要 10 到 60 秒，期间页面没有反应。用 Form B（在*模型*一栏）马上出结果。",
    "Solving CC with Form A, an integer program: this can take some seconds.": "正在用 Form A 求解 CC，这是一个整数规划：可能要几秒钟。",
    ", because the study's own books are stored for its 24 dates only": "，因为研究自己的持仓只保存了 24 个日期",
    "The book of CC differs a little from the saved one. Its search stops at any book within 0.01 bp of the smallest cost, and another processor can stop at a neighbour.": "CC 的持仓和保存的略有不同。它的搜索只要离最小成本不到 0.01 bp 就会停止，换一个处理器，可能停在相邻的持仓上。",
    "The book of {methods} is not the one that the study saved: do not trust the lab.": "{methods} 的持仓和研究保存的不一致：不要相信这里的结果。",
    "No method holds a position.": "所有方法都是空仓。",
    "No method holds a position, so no limit is used.": "所有方法都是空仓，所以没有用到任何限额。",
    "The value of information cannot be computed: {fault}.": "无法计算信息的价值：{fault}。",
    "Try again": "重试",
    "differ by {distance} of NAV in total": "合计相差 {distance} 的 NAV",
    "The three periods of the study and the stress weeks: ": "本研究的三个时期和压力周：",
    "How each algorithm ended on each tree.": "每种算法在每棵树上怎样结束。",
    "every file has its hash and can be read": "每个文件的指纹都对得上，都能读取",
    "Research package": "研究代码包",
    "same book": "同样的持仓",
    "less than 0.01 s": "不到 0.01 秒",
    "a Sharpe ratio needs at least three weeks": "计算 Sharpe 至少需要三周",
    "the returns do not vary: the Sharpe ratio is not defined": "收益没有变化：Sharpe 没有定义",
    "an interval for a mean needs at least six weeks": "计算均值的区间至少需要六周",
    """
**How it runs.** There is no server behind this page. Python, Streamlit and the two solvers run
in your browser; they are downloaded from a public package CDN at exact versions. Nothing you
do here is sent anywhere. The site is tested in Chrome, Firefox and WebKit, the engine of Safari. The
pages fit the screen of a phone, but the lab is made for a computer and was not tried on a real phone.
""": "**怎样运行。** 这个页面背后没有服务器。Python、Streamlit 和两个求解器都在你的浏览器里运行，它们从公共的软件包 CDN 下载，版本固定。你在这里做的事不会发送到任何地方。网站在 Chrome、Firefox 和 WebKit（Safari 的内核）上测试过。页面可以在手机上看，但实验室是为电脑设计的，没有在真实的手机上试过。",
    "Reading the saved results, loading the research package and solving two small problems…": "正在读取保存的结果，加载研究代码，并求解两个小问题……",
    "Solving seven weekly decisions of the study again, one for each method…": "正在重新求解研究的七个每周决策，每种方法一个……",
    "✗ failed": "✗ 失败",
    "The app cannot be checked: {fault}": "无法检查应用：{fault}",
    "Some saved results are not the ones that were built: the pages that need them stay closed.": "有些保存的结果和生成时不一致：需要它们的页面暂不开放。",
    "The research code or a solver is not as expected here: the lab stays closed.": "研究代码或某个求解器和预期不符：实验室暂不开放。",
    "The decisions cannot be solved again: {fault}.": "无法重新求解这些决策：{fault}。",
    "A book found here is not the one that the study saved: do not trust the lab here.": "这里得到的某个持仓和研究保存的不一致：不要相信这里的实验室。",
    "This page cannot be shown. {fault}": "无法显示本页。{fault}",
    "source code": "源代码",
    "Resume": "继续",
    " (paused)": "（已暂停）",
    """
**What this is.** A demonstration built on the final project of the course IFT6512
*Programmation stochastique* (Université de Montréal, autumn 2026). It explains the study, shows
its saved results and lets you run its models. The study, its code and its report are in the
[repository]({repository}).

**What it is not.** The app is not part of the graded work: the report names commit
`{commit}` of the repository as the version of its code and data, and that commit
holds no app. {notice}

**How it was built.** With an AI coding assistant (Claude Code, models Claude Fable 5.2 and Claude
Opus 5.6, December 2026), from specifications approved by the author of the study. The research code is used
unchanged, and automated tests (folder `app/tests` of the repository) must pass before the site
is published.
""": """
**这是什么。** 这个演示应用基于课程 IFT6512 *Programmation stochastique*（Université de Montréal，2026 年秋季）的期末项目。它讲解这项研究，展示保存的结果，也让你自己运行其中的模型。研究、代码和报告都在 [GitHub 仓库]({repository})里。

**这不是什么。** 这个应用不是评分作业的一部分：报告指明，它的代码和数据对应仓库的 commit `{commit}`，那个版本里还没有这个应用。{notice}

**怎样做出来的。** 由 AI 编程助手（Claude Code，模型 Claude Fable 5.2 和 Claude Opus 5.6，2026 年 12 月）按照研究作者认可的规格说明编写。研究代码原样使用，没有改动；自动测试（仓库的 `app/tests` 文件夹）全部通过后，网站才会发布。
""",
}
