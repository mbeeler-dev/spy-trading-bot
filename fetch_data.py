"""
fetch_data.py - download real daily price history from Alpaca into a CSV
for backtest.py. Uses the same keys as bot.py (from your .env file).

Usage:
    python fetch_data.py              # SPY since 2016 -> SPY.csv
    python fetch_data.py QQQ 2018     # any symbol, any start year
"""

import os
import sys
from datetime import datetime, timedelta

import pandas as pd
from dotenv import load_dotenv
from alpaca.data.enums import DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

load_dotenv()
symbol = sys.argv[1].upper() if len(sys.argv) > 1 else "SPY"
start_year = int(sys.argv[2]) if len(sys.argv) > 2 else 2016

client = StockHistoricalDataClient(os.getenv("ALPACA_API_KEY"), os.getenv("ALPACA_SECRET_KEY"))
def fetch(feed):
    req = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame.Day,
        start=datetime(start_year, 1, 1),
        end=datetime.now() - timedelta(minutes=20),  # free plans can't use the last 15 min of SIP data
        feed=feed,
    )
    return client.get_stock_bars(req).df


# SIP = data from all US exchanges (complete history). IEX = one exchange (has gaps in older years).
try:
    bars = fetch(DataFeed.SIP)
    print("Using full-market (SIP) data.")
except Exception as e:
    print(f"SIP data not available on your plan ({e}). Falling back to IEX, which may have gaps.")
    bars = fetch(DataFeed.IEX)
if isinstance(bars.index, pd.MultiIndex):
    bars = bars.xs(symbol, level="symbol")

out = pd.DataFrame({"date": bars.index.date, "close": bars["close"].values})
path = f"{symbol}.csv"
out.to_csv(path, index=False)
print(f"Saved {len(out)} days of {symbol} prices ({out['date'].iloc[0]} to {out['date'].iloc[-1]}) to {path}")
