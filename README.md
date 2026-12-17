# Momentum Strategy Scanner

A research dashboard for Indian equity swing-momentum candidates, designed around a 2–8 week holding horizon.

## Strategy under evaluation

The initial hypothesis combines:
- Trend: price above the 50-day and 200-day moving averages, with the 50-day average above and rising.
- Relative strength: 3-month and 6-month performance compared with the Nifty 50.
- Pullback: retracement towards the 20-day or 50-day average, ideally on quieter volume.
- Confirmation: a bullish daily close before a candidate is considered a confirmed entry.
- Risk: an initial stop informed by recent swing structure and ATR; candidates with excessive stop distance are filtered.

These are starting research rules, not proven profitable parameters. They must be validated with chronological backtests, realistic transaction costs and slippage, and attention to NIFTY 500 survivorship bias before being used for live decisions.

## Intended workflow

1. Refresh end-of-day market data for the NIFTY 500 universe and Nifty benchmark.
2. Calculate trend, relative-strength, pullback, confirmation, and risk metrics.
3. Review momentum leaders, pullback watchlist, and confirmed candidates.
4. Record trades separately and evaluate results, drawdown, expectancy, and stop-loss frequency.

## Important limitations

This project is a research and screening aid, not investment advice or an order-execution system. A scanner signal is not a recommendation to buy. Data-provider availability, corporate actions, historical index membership, taxes, brokerage, and slippage can materially affect results. Never use an unfinished intraday candle for an end-of-day signal.

## Status

Initial repository setup. Scanner, data-refresh automation, dashboard, tests, and reproducible backtesting are to be added in subsequent commits.
