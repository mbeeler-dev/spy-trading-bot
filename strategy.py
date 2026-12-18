"""
strategy.py - the "brain" of the bot.

Strategy: Golden cross (50-day / 200-day moving averages).
  - FAST average = average closing price of the last 50 days
  - SLOW average = average closing price of the last 200 days
  - Be INVESTED whenever the fast average is above the slow average
    (the long-term trend is up)
  - Be in CASH whenever the fast average is below the slow average
    (the long-term trend is down, e.g. the 2022 bear market)

In compare.py on SPY 2018-2026 this trailed buy-and-hold by about 2% a year,
but with a smaller worst-case drop (-19% vs -25%) and only ~5 trades in 8 years.
It is a risk-reduction strategy, not a way to beat the market.

The logic is separate from the broker code so it can be tested on history
(backtest.py, compare.py) before it ever touches money (bot.py).
"""

import pandas as pd

# ---- Tunable settings -------------------------------------------------------
FAST_WINDOW = 50          # days in the fast moving average
SLOW_WINDOW = 200         # days in the slow moving average
# No stop-loss: the tested golden cross version didn't use one, and the
# 200-day trend already gets you out of long downturns.


def add_indicators(prices: pd.DataFrame) -> pd.DataFrame:
    """Takes a DataFrame with a 'close' column and adds the moving averages."""
    df = prices.copy()
    df["fast_ma"] = df["close"].rolling(FAST_WINDOW).mean()
    df["slow_ma"] = df["close"].rolling(SLOW_WINDOW).mean()
    return df


def get_signal(df: pd.DataFrame, in_position: bool, entry_price: float | None = None) -> str:
    """
    Looks at the most recent row of data and returns one of:
      "BUY", "SELL", or "HOLD"

    This checks the trend's current STATE (is fast above slow?), not just the
    day it crossed. So if you start the bot in the middle of an uptrend, it
    buys right away instead of waiting months for the next crossover.
    """
    if len(df) < SLOW_WINDOW:
        return "HOLD"  # not enough history yet

    last = df.iloc[-1]
    uptrend = last["fast_ma"] > last["slow_ma"]

    if not in_position and uptrend:
        return "BUY"
    if in_position and not uptrend:
        return "SELL"
    return "HOLD"
