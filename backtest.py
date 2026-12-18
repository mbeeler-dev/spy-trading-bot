"""
backtest.py - test the strategy on PAST prices before risking anything.

Usage:
  python backtest.py --demo                 # uses made-up random prices (just to see it work)
  python backtest.py --csv SPY.csv          # uses a real price history file

The CSV needs a date column and a close column (e.g. a download from Yahoo
Finance or Nasdaq.com: columns "Date" and "Close" or "Close/Last").

It replays history one day at a time, asking strategy.py what to do, and
compares the result against simply buying and holding.
"""

import argparse
import numpy as np
import pandas as pd

from strategy import add_indicators, get_signal

STARTING_CASH = 1_000.00
COST_PER_TRADE_PCT = 0.0005   # 0.05% for slippage/spread - real trading is never free


def load_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    date_col = next(c for c in df.columns if "date" in c)
    close_col = next(c for c in df.columns if c in ("close", "close/last", "adj close"))
    df = df[[date_col, close_col]].rename(columns={date_col: "date", close_col: "close"})
    df["close"] = df["close"].astype(str).str.replace("$", "", regex=False).astype(float)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").set_index("date")


def demo_prices(days: int = 750, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    returns = rng.normal(0.0004, 0.012, days)  # roughly stock-like daily moves
    close = 100 * np.exp(np.cumsum(returns))
    dates = pd.bdate_range("2023-01-02", periods=days)
    return pd.DataFrame({"close": close}, index=dates)


def run_backtest(prices: pd.DataFrame) -> None:
    df = add_indicators(prices)
    cash, shares, entry_price = STARTING_CASH, 0.0, None
    trades = []

    for i in range(1, len(df)):
        window = df.iloc[: i + 1]
        price = window["close"].iloc[-1]
        signal = get_signal(window, in_position=shares > 0, entry_price=entry_price)

        if signal == "BUY" and shares == 0:
            shares = cash * (1 - COST_PER_TRADE_PCT) / price
            cash, entry_price = 0.0, price
            trades.append(("BUY", window.index[-1].date(), price))
        elif signal == "SELL" and shares > 0:
            cash = shares * price * (1 - COST_PER_TRADE_PCT)
            trades.append(("SELL", window.index[-1].date(), price, price / entry_price - 1))
            shares, entry_price = 0.0, None

    final_value = cash + shares * df["close"].iloc[-1]
    buy_hold = STARTING_CASH * df["close"].iloc[-1] / df["close"].iloc[0]
    closed = [t for t in trades if t[0] == "SELL"]
    wins = [t for t in closed if t[3] > 0]

    print("\nTrades:")
    for t in trades:
        extra = f"  ({t[3]:+.1%})" if t[0] == "SELL" else ""
        print(f"  {t[0]:4}  {t[1]}  @ ${t[2]:,.2f}{extra}")

    print("\n================ RESULTS ================")
    print(f"Period:            {df.index[0].date()} to {df.index[-1].date()}")
    print(f"Starting money:    ${STARTING_CASH:,.2f}")
    print(f"Bot ended with:    ${final_value:,.2f}  ({final_value / STARTING_CASH - 1:+.1%})")
    print(f"Buy & hold:        ${buy_hold:,.2f}  ({buy_hold / STARTING_CASH - 1:+.1%})")
    print(f"Round trips:       {len(closed)}   Winners: {len(wins)}")
    verdict = "BEAT" if final_value > buy_hold else "DID NOT BEAT"
    print(f"The bot {verdict} simply buying and holding.")
    print("=========================================\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--csv", help="path to a price history CSV")
    p.add_argument("--demo", action="store_true", help="use random demo prices")
    args = p.parse_args()
    if args.csv:
        run_backtest(load_csv(args.csv))
    else:
        print("Using random DEMO prices (not real market data).")
        run_backtest(demo_prices())
