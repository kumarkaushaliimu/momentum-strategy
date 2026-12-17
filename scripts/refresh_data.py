#!/usr/bin/env python3
"""Build end-of-day NIFTY 500 trend/relative-strength/pullback candidates."""
from __future__ import annotations

import json
import math
import time
from datetime import datetime, time as dt_time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config.json").read_text())
OUT = ROOT / "data" / "momentum.json"
IST = ZoneInfo("Asia/Kolkata")


def safe_float(value):
    try:
        number = float(value)
        return round(number, 3) if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    result = 100 - (100 / (1 + rs))
    return result.fillna(100).where(loss.ne(0), 100)


def indicators(frame: pd.DataFrame) -> dict | None:
    frame = frame.dropna(subset=["Close"]).copy()
    if len(frame) < int(CONFIG["minimum_history"]):
        return None
    close = frame["Close"].astype(float)
    high = frame["High"].astype(float)
    low = frame["Low"].astype(float)
    volume = frame["Volume"].astype(float)
    sma20, sma50, sma200 = close.rolling(20).mean(), close.rolling(50).mean(), close.rolling(200).mean()
    prev_close = close.shift(1)
    tr = pd.concat([(high-low), (high-prev_close).abs(), (low-prev_close).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    avg_vol20 = volume.rolling(20).mean()
    avg_traded_value20_cr = (close * volume).rolling(20).mean() / 1e7
    daily_change = close.diff()
    lookback = int(CONFIG["accumulation_lookback"])
    up_vol = volume.where(daily_change > 0).tail(lookback).mean()
    down_vol = volume.where(daily_change < 0).tail(lookback).mean()
    up_down_volume_ratio = (up_vol / down_vol) if pd.notna(up_vol) and pd.notna(down_vol) and down_vol > 0 else None
    last = close.iloc[-1]
    rs3 = (last / close.iloc[-1- int(CONFIG["relative_strength_lookback_3m"])] - 1) * 100
    rs6 = (last / close.iloc[-1- int(CONFIG["relative_strength_lookback_6m"])] - 1) * 100
    return {
        "date": frame.index[-1].strftime("%Y-%m-%d"),
        "price": safe_float(last),
        "sma20": safe_float(sma20.iloc[-1]),
        "sma50": safe_float(sma50.iloc[-1]),
        "sma200": safe_float(sma200.iloc[-1]),
        "sma50_prev20": safe_float(sma50.iloc[-21]),
        "rsi14": safe_float(rsi(close).iloc[-1]),
        "atr14": safe_float(atr.iloc[-1]),
        "volume": safe_float(volume.iloc[-1]),
        "avg_volume20": safe_float(avg_vol20.iloc[-1]),
        "avg_traded_value20_cr": safe_float(avg_traded_value20_cr.iloc[-1]),
        "up_down_volume_ratio20": safe_float(up_down_volume_ratio),
        "volume_ratio": safe_float(volume.iloc[-1] / avg_vol20.iloc[-1]) if avg_vol20.iloc[-1] else None,
        "return3m": safe_float(rs3),
        "return6m": safe_float(rs6),
        "swing_low20": safe_float(low.tail(20).min()),
        "prev_close": safe_float(close.iloc[-2]),
    }


def get_universe(warnings: list[str]) -> pd.DataFrame:
    url = CONFIG["universe_url"]
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
        "Accept": "text/csv,application/csv,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.nseindia.com/",
    }
    try:
        response = requests.get(url, headers=headers, timeout=25)
        response.raise_for_status()
        from io import StringIO
        df = pd.read_csv(StringIO(response.text))
        required = {"Symbol", "Company Name"}
        if not required.issubset(df.columns) or len(df) < 400:
            raise ValueError(
                f"Unexpected NIFTY 500 CSV response: columns={list(df.columns)}, rows={len(df)}"
            )
        df.to_csv(ROOT / "data" / "universe.csv", index=False)
        return df
    except Exception as exc:
        cached = ROOT / "data" / "universe.csv"
        if cached.exists():
            warnings.append(f"Live NIFTY 500 constituent download failed; using cached universe: {exc}")
            return pd.read_csv(cached)
        raise RuntimeError(f"Could not download NIFTY 500 constituents and no cached data/universe.csv exists: {exc}")


def extract_ticker_frame(raw: pd.DataFrame, ticker: str) -> pd.DataFrame | None:
    if raw is None or raw.empty:
        return None
    if isinstance(raw.columns, pd.MultiIndex):
        if ticker not in raw.columns.get_level_values(0):
            return None
        frame = raw[ticker].copy()
    else:
        frame = raw.copy()
    needed = {"Open", "High", "Low", "Close", "Volume"}
    if not needed.issubset(set(frame.columns)):
        return None
    return frame


def main():
    now = datetime.now(IST)
    warnings: list[str] = []
    universe = get_universe(warnings)
    symbol_col = next((c for c in universe.columns if c.strip().lower() in {"symbol", "ticker"}), None)
    name_col = next((c for c in universe.columns if c.strip().lower() in {"company name", "company"}), None)
    if not symbol_col:
        raise RuntimeError(f"Could not find Symbol column in NIFTY constituent CSV. Columns: {list(universe.columns)}")
    stocks = []
    symbols = []
    for _, row in universe.iterrows():
        symbol = str(row[symbol_col]).strip()
        if symbol and symbol.lower() != "nan":
            stocks.append({"symbol": symbol, "company": str(row[name_col]).strip() if name_col else symbol})
            symbols.append(symbol + ".NS")

    benchmark_raw = yf.download(CONFIG["benchmark"], period=CONFIG["history_period"], interval="1d",
                                 auto_adjust=True, progress=False, threads=False)
    benchmark_frame = benchmark_raw.copy()
    if isinstance(benchmark_frame.columns, pd.MultiIndex):
        if CONFIG["benchmark"] in benchmark_frame.columns.get_level_values(-1):
            benchmark_frame = benchmark_frame.xs(CONFIG["benchmark"], axis=1, level=-1)
        else:
            benchmark_frame = benchmark_frame.xs(CONFIG["benchmark"], axis=1, level=0)
    benchmark_close = benchmark_frame["Close"].dropna() if "Close" in benchmark_frame else pd.Series(dtype=float)
    benchmark_close.index = pd.to_datetime(benchmark_close.index).tz_localize(None)
    if now.time() < dt_time(15, 35) and len(benchmark_close) and benchmark_close.index[-1].date() == now.date():
        benchmark_close = benchmark_close.iloc[:-1]
    if len(benchmark_close) < 130:
        raise RuntimeError("Insufficient Nifty benchmark history from Yahoo Finance.")

    # Fetch in small batches to reduce request pressure and isolate missing tickers.
    rows = []
    failures = []
    batch_size = int(CONFIG["batch_size"])
    for start in range(0, len(symbols), batch_size):
        batch = symbols[start:start + batch_size]
        try:
            raw = yf.download(batch, period=CONFIG["history_period"], interval="1d",
                              auto_adjust=True, group_by="ticker", progress=False, threads=True)
            for stock, ticker in zip(stocks[start:start + batch_size], batch):
                frame = extract_ticker_frame(raw, ticker)
                if frame is None:
                    failures.append(stock["symbol"])
                    continue
                # Do not use today's unfinished candle when run during Indian market hours.
                frame = frame.copy()
                frame.index = pd.to_datetime(frame.index).tz_localize(None)
                if now.time() < dt_time(15, 35) and len(frame) and frame.index[-1].date() == now.date():
                    frame = frame.iloc[:-1]
                stats = indicators(frame)
                if not stats:
                    failures.append(stock["symbol"])
                    continue
                bclose = benchmark_close.copy()
                bclose.index = pd.to_datetime(bclose.index).tz_localize(None)
                common = frame.index.intersection(bclose.index)
                if len(common) < 127:
                    failures.append(stock["symbol"])
                    continue
                stock_close = frame.loc[common, "Close"].astype(float)
                bench = bclose.loc[common].astype(float)
                stats["rs3m_vs_nifty"] = safe_float(((stock_close.iloc[-1] / stock_close.iloc[-64]) /
                                                        (bench.iloc[-1] / bench.iloc[-64]) - 1) * 100)
                stats["rs6m_vs_nifty"] = safe_float(((stock_close.iloc[-1] / stock_close.iloc[-127]) /
                                                        (bench.iloc[-1] / bench.iloc[-127]) - 1) * 100)
                stats.update(stock)
                rows.append(stats)
        except Exception as exc:
            failures.extend(s.replace(".NS", "") for s in batch)
            warnings.append(f"Batch {start // batch_size + 1} failed: {exc}")
        time.sleep(1.0)

    if not rows:
        raise RuntimeError("No valid stock data downloaded. Check Yahoo Finance availability and try again.")
    df = pd.DataFrame(rows)
    df["trend_ok"] = (df.price > df.sma50) & (df.price > df.sma200) & (df.sma50 > df.sma200) & (df.sma50 > df.sma50_prev20)
    df["rs_score"] = 0.5 * df.rs3m_vs_nifty.fillna(-999) + 0.5 * df.rs6m_vs_nifty.fillna(-999)
    # Stage 1 liquidity gate: 20-session average traded value, not share volume alone.
    df["liquid_ok"] = df.avg_traded_value20_cr >= float(CONFIG["min_avg_traded_value20_cr"])
    eligible = df[df.trend_ok & df.liquid_ok & (df.rs3m_vs_nifty > 0) & (df.rs6m_vs_nifty > 0)].copy()
    cutoff = eligible.rs_score.quantile(1 - float(CONFIG["top_rs_percentile"]) / 100) if len(eligible) else float("inf")
    df["rs_leader"] = (df.rs_score >= cutoff) & df.liquid_ok

    df["dist_sma20_pct"] = (df.price / df.sma20 - 1) * 100
    df["dist_sma50_pct"] = (df.price / df.sma50 - 1) * 100
    near_sma20 = df.dist_sma20_pct.abs() <= float(CONFIG["pullback_sma20_pct"])
    near_sma50 = df.dist_sma50_pct.abs() <= float(CONFIG["pullback_sma50_pct"])
    df["pullback_watch"] = df.trend_ok & df.rs_leader & (near_sma20 | near_sma50) & (
        df.rsi14.between(38, 65)) & (df.volume_ratio < 1.15)
    # Conservative confirmation: last completed candle closes above prior session close.
    # This is a candidate flag, not an instruction to trade.
    df["confirmed_entry"] = df.pullback_watch & (df.price > df.sma20) & (df.price > df.prev_close) & (df.rsi14 > 45)
    df["stop"] = df.swing_low20 - 0.5 * df.atr14
    df["risk_pct"] = (df.price - df.stop) / df.price * 100
    df["risk_ok"] = (df.risk_pct > 0) & (df.risk_pct <= float(CONFIG["max_stop_pct"]))
    df["confirmed_entry"] = df.confirmed_entry & df.risk_ok
    # Informational breakout participation flag; deliberately not a hard entry gate.
    df["volume_expansion"] = df.volume_ratio >= float(CONFIG["volume_expansion_ratio"])
    df["accumulation_positive"] = df.up_down_volume_ratio20 >= float(CONFIG["accumulation_ratio_positive"])
    df["accumulation_negative"] = df.up_down_volume_ratio20 <= float(CONFIG["accumulation_ratio_negative"])
    df["status"] = np.select([df.confirmed_entry, df.pullback_watch, df.trend_ok],
                             ["CONFIRMED CANDIDATE", "PULLBACK WATCH", "TRENDING"], default="NOT QUALIFIED")
    df = df.sort_values(["confirmed_entry", "rs_score"], ascending=[False, False])

    regime = "UNKNOWN"
    try:
        b = benchmark_close.dropna()
        b50, b200 = b.rolling(50).mean(), b.rolling(200).mean()
        if len(b) >= 200:
            regime = "BULLISH" if b.iloc[-1] > b50.iloc[-1] and b50.iloc[-1] > b200.iloc[-1] else (
                "BEARISH" if b.iloc[-1] < b200.iloc[-1] and b50.iloc[-1] < b50.iloc[-21] else "CAUTIOUS")
    except Exception:
        pass

    records = []
    for _, row in df.iterrows():
        rec = {}
        for key in ["symbol", "company", "date", "status"]:
            rec[key] = str(row[key])
        for key in ["price", "sma20", "sma50", "sma200", "rsi14", "atr14", "volume_ratio",
                    "return3m", "return6m", "rs3m_vs_nifty", "rs6m_vs_nifty", "rs_score",
                    "dist_sma20_pct", "dist_sma50_pct", "swing_low20", "stop", "risk_pct",
                    "avg_traded_value20_cr", "up_down_volume_ratio20"]:
            rec[key] = safe_float(row[key])
        rec["trend_ok"] = bool(row.trend_ok)
        rec["liquid_ok"] = bool(row.liquid_ok)
        rec["volume_expansion"] = bool(row.volume_expansion)
        rec["accumulation_positive"] = bool(row.accumulation_positive)
        rec["accumulation_negative"] = bool(row.accumulation_negative)
        rec["rs_leader"] = bool(row.rs_leader)
        rec["pullback_watch"] = bool(row.pullback_watch)
        rec["confirmed_entry"] = bool(row.confirmed_entry)
        records.append(rec)

    payload = {
        "generated_at": now.isoformat(),
        "data_as_of": max(r["date"] for r in records),
        "market_regime": regime,
        "universe_count": len(stocks),
        "downloaded_count": len(records),
        "failed_count": len(set(failures)),
        "warnings": warnings + ([f"Could not retrieve usable data for {len(set(failures))} symbols."] if failures else []),
        "strategy_note": "Research candidates only. Validate with a point-in-time backtest and costs before trading.",
        "rules": {
            "min_avg_traded_value20_cr": float(CONFIG["min_avg_traded_value20_cr"]),
            "accumulation_lookback": int(CONFIG["accumulation_lookback"]),
            "accumulation_ratio_positive": float(CONFIG["accumulation_ratio_positive"]),
            "accumulation_ratio_negative": float(CONFIG["accumulation_ratio_negative"]),
            "volume_expansion_ratio": float(CONFIG["volume_expansion_ratio"]),
            "top_rs_percentile": float(CONFIG["top_rs_percentile"]),
            "pullback_sma20_pct": float(CONFIG["pullback_sma20_pct"]),
            "pullback_sma50_pct": float(CONFIG["pullback_sma50_pct"]),
            "max_stop_pct": float(CONFIG["max_stop_pct"])
        },
        "stocks": records
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, allow_nan=False))
    print(f"Wrote {len(records)} stocks to {OUT}; as of {payload['data_as_of']}; regime={regime}")


if __name__ == "__main__":
    main()
