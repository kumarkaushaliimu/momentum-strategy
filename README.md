# Momentum Strategy Scanner

A research dashboard for Indian equity swing-momentum candidates, designed around a 2–8 week holding horizon. This is a separate experiment from the Darvas Box scanner.

## Strategy hypothesis

- **Stage 1 — Trend, relative strength and liquidity:** price above 50-day and 200-day moving averages; 50-day average above the 200-day and rising; positive 3M/6M relative strength versus Nifty; top 30% blended RS score; 20-session average traded value ≥ ₹5 crore/day.
- **Relative strength:** 3-month and 6-month performance versus Nifty 50; rank trend-qualified stocks by blended relative strength.
- **Pullback:** price within 3% of SMA20 or 4% of SMA50; RSI 38–65; latest volume below 1.15× its 20-session average.
- **Volume context:** 20-session average volume on up days divided by average volume on down days is displayed as an informational accumulation/distribution lean (≥1.15 / ≤0.85). It is not a hard filter.
- **Volume expansion:** flagged separately when latest volume is ≥1.2× its 20-session average; not mandatory for candidate status.
- **Confirmation:** latest completed close above the prior close and 20-day average.
- **Risk:** initial stop estimated from the 20-session swing low minus 0.5×ATR(14); filter candidates with positive stop distance no greater than 7%.

These are research hypotheses, not optimized or proven profitable parameters. The first version is a screening tool. It does not yet contain a point-in-time historical backtest.

## Dashboard views and visible rules

Each dashboard tab now displays its own inclusion criteria. Thresholds are configurable in `config.json`. The initial liquidity floor is ₹5 crore average daily traded value over 20 sessions; treat this as a starting hypothesis, not an optimized cutoff. Test ₹2 crore, ₹5 crore and ₹10 crore variants in a proper historical backtest before relying on it. The accumulation ratio and volume-expansion flag are contextual signals, not mandatory filters.

## Dashboard views

- Overview and market regime
- Momentum leaders
- Pullback watchlist
- Confirmed candidates
- Local browser trade journal (stored in this browser's local storage only)

## Setup

Requirements: Python 3.11+

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/refresh_data.py
python -m http.server 8000
```

Open http://localhost:8000.

## GitHub Actions refresh

1. Open the repository's **Actions** tab.
2. Select **Refresh Momentum Data**.
3. Click **Run workflow** to refresh manually.
4. The workflow also runs on weekdays at 16:30 IST (subject to GitHub Actions availability).
5. It commits updated `data/momentum.json` and the cached constituent list.

The dashboard is a static site. To publish it, open **Settings → Pages**, choose **Deploy from a branch**, select `main` and `/(root)`, and save. GitHub will display the Pages URL after publishing.

## Data and methodology notes

- Constituents: NIFTY 500 CSV from Nifty Indices, cached as `data/universe.csv` after a successful download.
- Prices: Yahoo Finance daily adjusted OHLCV; NSE symbols use the `.NS` suffix.
- Benchmark: Yahoo Finance Nifty 50 symbol `^NSEI`.
- The refresh script avoids using today's candle when it runs before 15:35 IST.
- Yahoo Finance may throttle, omit symbols, or revise historical data. Review data warnings after each refresh.
- The current universe is not historical point-in-time membership. Backtests using it for prior years would suffer survivorship bias.
- Current screening rules have not been validated for transaction costs, taxes, slippage, liquidity, corporate actions, or realistic portfolio constraints.
- Trade journal data is stored only in the browser and is not synced or backed up.

## Before using real capital

Build and validate a chronological backtest with point-in-time index constituents, realistic execution assumptions, costs, position sizing, portfolio exposure limits, and out-of-sample periods. Compare it with Darvas and a passive benchmark. Do not assume that a higher win rate or a visually attractive shortlist implies positive expectancy.

This project is a research aid, not investment advice or an order-execution system. A displayed candidate is not an instruction to buy or sell.
