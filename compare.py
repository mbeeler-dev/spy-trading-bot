"""
compare.py - test several strategies side by side against buy-and-hold.

Usage:
    python compare.py SPY.csv

To avoid fooling ourselves (overfitting), every strategy is scored on two
separate periods:
  - TRAIN: older data  (before 2023)
  - TEST:  newer data  (2023 onward) - the honest check
A strategy is only worth using if it holds up in BOTH periods.

Columns:
  Return   = total gain over the period
  Per yr   = average yearly gain (CAGR)
  Max drop = worst fall from a peak (lower is less scary)
  Trades   = number of buys + sells (each one costs a little and may be taxed)
"""

import sys

import numpy as np
import pandas as pd

from backtest import load_csv

SPLIT_DATE = "2023-01-01"
COST = 0.0005  # 0.05% per trade for spread/slippage


# ---- Strategies: each returns a Series of 1 (invested) or 0 (cash) ----------

def buy_and_hold(c: pd.Series) -> pd.Series:
    return pd.Series(1.0, index=c.index)


def current_bot(c: pd.Series) -> pd.Series:
    """What the bot does now: 20/50 crossover with an 8% stop-loss."""
    fast, slow = c.rolling(20).mean(), c.rolling(50).mean()
    pos, holding, entry = [], False, None
    for i in range(len(c)):
        if i == 0 or np.isnan(slow.iloc[i - 1]):
            pos.append(0.0)
            continue
        up = fast.iloc[i - 1] <= slow.iloc[i - 1] and fast.iloc[i] > slow.iloc[i]
        down = fast.iloc[i - 1] >= slow.iloc[i - 1] and fast.iloc[i] < slow.iloc[i]
        if holding and (down or c.iloc[i] <= entry * 0.92):
            holding = False
        elif not holding and up:
            holding, entry = True, c.iloc[i]
        pos.append(1.0 if holding else 0.0)
    return pd.Series(pos, index=c.index)


def trend_200(c: pd.Series) -> pd.Series:
    """Invested whenever price is above its 200-day average (with a 2% buffer
    so it doesn't flip back and forth on tiny moves). Exits only in real downtrends."""
    ma = c.rolling(200).mean()
    pos, holding = [], True
    for p, m in zip(c, ma):
        if not np.isnan(m):
            if holding and p < m * 0.98:
                holding = False
            elif not holding and p > m * 1.02:
                holding = True
        pos.append(1.0 if holding else 0.0)
    return pd.Series(pos, index=c.index)


def golden_cross(c: pd.Series) -> pd.Series:
    """Invested while the 50-day average is above the 200-day average."""
    fast, slow = c.rolling(50).mean(), c.rolling(200).mean()
    return (fast > slow).astype(float).where(slow.notna(), 1.0)


def monthly_10mo(c: pd.Series) -> pd.Series:
    """Checks only once a month: invested if the month-end price is above its
    10-month average. Very few trades, so low costs and taxes."""
    monthly = c.resample("ME").last()
    signal = (monthly > monthly.rolling(10).mean()).astype(float).where(monthly.rolling(10).mean().notna(), 1.0)
    return signal.reindex(c.index, method="ffill").fillna(1.0)


STRATEGIES = {
    "Buy & hold": buy_and_hold,
    "Current bot (20/50 + stop)": current_bot,
    "200-day trend filter": trend_200,
    "Golden cross (50/200)": golden_cross,
    "Monthly 10-month filter": monthly_10mo,
}


# ---- Scoring -----------------------------------------------------------------

def score(c: pd.Series, pos: pd.Series) -> dict:
    daily = c.pct_change().fillna(0)
    held = pos.shift(1).fillna(0)                 # decide at close, hold next day
    changes = held.diff().abs().fillna(held.iloc[0])
    equity = (1 + held * daily - changes * COST).cumprod()
    years = (c.index[-1] - c.index[0]).days / 365.25
    total = equity.iloc[-1] - 1
    return {
        "Return": total,
        "Per yr": (1 + total) ** (1 / years) - 1 if years > 0 else 0,
        "Max drop": (equity / equity.cummax() - 1).min(),
        "Trades": int(changes.sum()),
    }


def report(title: str, c: pd.Series, positions: dict) -> None:
    print(f"\n{title}: {c.index[0].date()} to {c.index[-1].date()}")
    print(f"  {'Strategy':30} {'Return':>9} {'Per yr':>8} {'Max drop':>9} {'Trades':>7}")
    for name, pos in positions.items():
        s = score(c, pos.loc[c.index])
        print(f"  {name:30} {s['Return']:>+9.1%} {s['Per yr']:>+8.1%} {s['Max drop']:>9.1%} {s['Trades']:>7}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python compare.py SPY.csv")
    close = load_csv(sys.argv[1])["close"]
    # Compute signals on the full history, then only SCORE from the point where
    # every strategy has enough history (200 trading days) to make a real decision.
    # Otherwise strategies that default to "invested" during warm-up get free credit.
    positions = {name: fn(close) for name, fn in STRATEGIES.items()}
    warm = close.index[min(210, len(close) - 1)]
    close = close[close.index >= warm]

    per_year = close.groupby(close.index.year).size()
    full_years = per_year.drop([close.index[0].year, close.index[-1].year], errors="ignore")
    print("Trading days per year in your data:", {int(y): int(n) for y, n in per_year.items()})
    if (full_years < 200).any():
        print("WARNING: some years have far fewer than ~250 days. The data has gaps,")
        print("so results for those years are unreliable.")

    report("TRAIN period", close[close.index < SPLIT_DATE], positions)
    report("TEST period ", close[close.index >= SPLIT_DATE], positions)
    report("FULL history", close, positions)
    print("\nA strategy is only convincing if it does well in BOTH train and test.")
    print("Lower 'Max drop' with similar returns can also be a win: less risk for the same reward.\n")
