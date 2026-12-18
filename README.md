# Starter Trading Bot (Alpaca + Python)

A simple, safety-first stock trading bot. It trades one symbol (SPY, an S&P 500 index fund,
by default) using a moving-average crossover strategy, and starts on **paper trading** (fake money).

> **Read this first.** Most retail trading bots lose money or underperform simply buying and holding
> an index fund. Treat this as a learning project. Paper trade for at least a month, and never put in
> money you can't afford to lose. This is not financial advice.

## Files

| File | What it does |
|---|---|
| `strategy.py` | The decision logic: when to buy, when to sell. No broker code. |
| `backtest.py` | Replays past prices through the strategy and compares it to buy-and-hold. |
| `bot.py` | Connects to Alpaca, checks the strategy, and places orders. |
| `.env.example` | Template for your API keys and settings. |
| `requirements.txt` | Python packages to install. |

## How it works

1. `bot.py` downloads ~600 days of daily closing prices for SPY from Alpaca.
2. `strategy.py` computes a **50-day** and a **200-day** moving average (the "golden cross").
3. If the 50-day is **above** the 200-day (long-term uptrend) and you're in cash → **BUY**.
4. If the 50-day is **below** the 200-day (long-term downtrend) and you're invested → **SELL**.
5. Otherwise → do nothing. Expect only a trade or two a year.

In `compare.py` on SPY 2018–2026, this trailed buy-and-hold by ~2%/year but had a smaller
worst drop (−19% vs −25%). Run `python compare.py SPY.csv` to see all strategies tested.

Safety rails in `bot.py`: paper mode by default, never more than 25% of the account per trade,
a kill switch that stops buying after a 15% drawdown, and a log of every decision in `bot.log`.

## Setup, step by step

**1. Install Python 3.10+** from python.org (on Windows, tick "Add Python to PATH").

**2. Create a free Alpaca account** at alpaca.markets. You don't need to deposit money for paper trading.

**3. Get paper API keys.** In the Alpaca dashboard, switch to the *Paper* account and generate API keys.
Copy the key and secret somewhere safe. Never share them or commit them to GitHub.

**4. Put the bot in a folder and install packages.** Open a terminal in the folder:
```bash
python -m venv venv
# Mac/Linux:
source venv/bin/activate
# Windows:
venv\Scripts\activate
pip install -r requirements.txt
```

**5. Add your keys.** Copy `.env.example` to `.env` and paste in your paper keys.

**6. Backtest first.**
```bash
python backtest.py --demo            # sanity check with random prices
python backtest.py --csv SPY.csv     # real history (download from Yahoo Finance or nasdaq.com)
```
If it doesn't beat buy-and-hold on real history, think hard before using it for real.

**7. Run the bot on paper.**
```bash
python bot.py
```
Run it once a day during market hours, ideally ~15 minutes before close (3:45 PM ET).

**8. Schedule it.**
- *Mac/Linux:* `crontab -e`, then add (adjust the path):
  `45 15 * * 1-5 cd /path/to/trading-bot && venv/bin/python bot.py`
- *Windows:* Task Scheduler → Create Basic Task → Daily at 3:45 PM →
  Program: `C:\path\to\trading-bot\venv\Scripts\python.exe`, Arguments: `bot.py`,
  Start in: `C:\path\to\trading-bot`
- Your computer must be on at that time. For always-on, use a cheap cloud server
  (e.g. a small VPS or PythonAnywhere's scheduled tasks).

**9. Going live (only after weeks of paper results you understand).** Fund your Alpaca live account,
create *live* keys, put them in `.env`, and set `LIVE_TRADING=true`. Start small.

## Customizing

- Different stock: change `SYMBOL` in `.env`.
- Strategy timing: change `FAST_WINDOW`, `SLOW_WINDOW`, `STOP_LOSS_PCT` in `strategy.py`, then re-backtest.
- Beware *overfitting*: tweaking settings until the backtest looks great usually means it fails live.

## Other brokers/apps this approach works with

The strategy file is broker-independent; only `bot.py` would change.
- **Alpaca** - stocks, ETFs, crypto; free paper trading; easiest API (used here).
- **Interactive Brokers** - stocks, options, futures, global markets; more powerful, harder setup.
- **Tradier / tastytrade** - options-focused.
- **Coinbase Advanced** - crypto.
- **OANDA** - forex.

Robinhood and most popular phone apps do not offer an official API for stock bots,
so avoid unofficial scripts that log in with your password.

## Taxes

Every sale is a taxable event. Frequent trading means short-term capital gains (taxed as income).
Alpaca sends a 1099; keep `bot.log` as a record.
