"""Stochastic programming for a multi-strategy, multi-asset portfolio.

The package follows the design memos in ``docs/specs`` (one module per memo):

=================  ===========================================================
Module             Memo
=================  ===========================================================
``data``           01 data, calendar, excess returns, futures roll repair
``risk``           02 EWMA volatility, floor, shrunk correlation
``sleeves``        03-08 the five rule-based strategies
``signals``        03 IC and the alpha rule
``scenarios``      09 filtered historical simulation and sampling
``limits``         10 the 24 limits and liquidity caps
``costs``          10 trading costs
``models``         11-13 chance-constrained, two-stage and multistage programs
``baselines``      14 B1-B3
``backtest``       14 the weekly backtest engine
``metrics``        14 performance measures
``experiments``    15 experiments E0-E5
=================  ===========================================================
"""

__version__ = "0.1.0"
