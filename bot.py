"""
bot.py - the live bot. Connects to Alpaca, checks the strategy, places orders.

Run it once a day near the market close (see README for scheduling):
    python bot.py

SAFETY FEATURES
  - Paper trading (fake money) unless you set LIVE_TRADING=true in .env
  - Only ever risks MAX_POSITION_PCT of your account on a trade
  - Kill switch: refuses to buy if the account is down more than MAX_DRAWDOWN_PCT
  - Skips everything if the market is closed
  - Logs every decision to bot.log so you can see what it did and why
"""

import json
import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from alpaca.data.enums import DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import MarketOrderRequest

from strategy import SLOW_WINDOW, add_indicators, get_signal

# ---- Settings (change these in .env, not here) ------------------------------
load_dotenv()
API_KEY = os.getenv("ALPACA_API_KEY")
API_SECRET = os.getenv("ALPACA_SECRET_KEY")
LIVE = os.getenv("LIVE_TRADING", "false").lower() == "true"
SYMBOL = os.getenv("SYMBOL", "SPY")
MAX_POSITION_PCT = float(os.getenv("MAX_POSITION_PCT", "0.25"))   # 25% of account max
MAX_DRAWDOWN_PCT = float(os.getenv("MAX_DRAWDOWN_PCT", "0.15"))   # stop buying if down 15%

STATE_FILE = Path(__file__).with_name("bot_state.json")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    handlers=[logging.FileHandler(Path(__file__).with_name("bot.log")), logging.StreamHandler()],
)
log = logging.getLogger("bot")


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2))


def get_prices(data_client: StockHistoricalDataClient) -> pd.DataFrame:
    """Download roughly the last 6 months of daily closing prices."""
    req = StockBarsRequest(
        symbol_or_symbols=SYMBOL,
        timeframe=TimeFrame.Day,
        start=datetime.now() - timedelta(days=SLOW_WINDOW * 3),
        feed=DataFeed.IEX,  # free data feed
    )
    bars = data_client.get_stock_bars(req).df
    if isinstance(bars.index, pd.MultiIndex):
        bars = bars.xs(SYMBOL, level="symbol")
    return bars[["close"]]


def main() -> None:
    if not API_KEY or not API_SECRET:
        sys.exit("Missing ALPACA_API_KEY / ALPACA_SECRET_KEY. Copy .env.example to .env and fill them in.")

    log.info("---- Bot run (%s mode, symbol %s) ----", "LIVE" if LIVE else "PAPER", SYMBOL)
    trading = TradingClient(API_KEY, API_SECRET, paper=not LIVE)
    data = StockHistoricalDataClient(API_KEY, API_SECRET)

    if not trading.get_clock().is_open:
        log.info("Market is closed. Nothing to do.")
        return

    account = trading.get_account()
    equity = float(account.equity)
    state = load_state()
    state.setdefault("starting_equity", equity)
    drawdown = 1 - equity / state["starting_equity"]
    log.info("Account value $%.2f (%.1f%% from start)", equity, -drawdown * 100)

    # Are we already holding the stock?
    try:
        position = trading.get_open_position(SYMBOL)
        qty = float(position.qty)
        entry_price = float(position.avg_entry_price)
    except Exception:
        qty, entry_price = 0.0, None

    df = add_indicators(get_prices(data))
    price = float(df["close"].iloc[-1])
    signal = get_signal(df, in_position=qty > 0, entry_price=entry_price)
    log.info("Price $%.2f | fast MA %.2f | slow MA %.2f | signal: %s",
             price, df["fast_ma"].iloc[-1], df["slow_ma"].iloc[-1], signal)

    if signal == "BUY" and qty == 0:
        if drawdown >= MAX_DRAWDOWN_PCT:
            log.warning("KILL SWITCH: account down %.1f%%. Not buying. Review before resetting.", drawdown * 100)
        else:
            dollars = min(equity * MAX_POSITION_PCT, float(account.buying_power))
            order = MarketOrderRequest(symbol=SYMBOL, notional=round(dollars, 2),
                                       side=OrderSide.BUY, time_in_force=TimeInForce.DAY)
            trading.submit_order(order_data=order)
            log.info("BUY order sent: $%.2f of %s", dollars, SYMBOL)

    elif signal == "SELL" and qty > 0:
        trading.close_position(SYMBOL)
        log.info("SELL: closed %s shares of %s (entry $%.2f, now $%.2f)", qty, SYMBOL, entry_price, price)

    else:
        log.info("No trade today.")

    save_state(state)


if __name__ == "__main__":
    main()
