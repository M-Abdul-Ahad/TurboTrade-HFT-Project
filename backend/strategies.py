# strategies.py
"""
10 strategy implementations for the Velocitas HFT engine.
Each strategy sends orders via order_matching_engine(order, shared_state, lock)
Order must include fields: {'id': strategy_id, 'side': 'BUY'/'SELL', 'qty': int, 'price': float}
"""

import numpy as np
import pandas as pd
from collections import deque
from engine_core import order_matching_engine
import math

# Generic config
COOLDOWN = 2  # ticks between orders for a single strategy

# Helper to send order (price included)
def _send_order(strategy_id, side, qty, price, shared_state, lock):
    order = {'id': strategy_id, 'side': side, 'qty': int(qty), 'price': float(price)}
    exec_summary = order_matching_engine(order, shared_state, lock)
    print(f"[{strategy_id}] ORDER EXECUTED: {side} {qty} @ {exec_summary['executed_price']} | realized={exec_summary['realized']:.2f}")
    return exec_summary

# Utility indicators implemented with rolling arrays delivered by deque
def _rolling_mean(arr, n):
    if len(arr) < n:
        return None
    return np.mean(list(arr)[-n:])

def _rolling_std(arr, n):
    if len(arr) < n:
        return None
    return np.std(list(arr)[-n:], ddof=0)

def _ema(series_list, n):
    # simple EMA on python list using pandas for reliability
    if len(series_list) < n:
        return None
    ser = pd.Series(series_list)
    return ser.ewm(span=n, adjust=False).iloc[-1]

def _macd_vals(series_list, fast=12, slow=26, signal=9):
    if len(series_list) < slow + signal:
        return None, None
    ser = pd.Series(series_list)
    macd = ser.ewm(span=fast, adjust=False).mean() - ser.ewm(span=slow, adjust=False).mean()
    sig = macd.ewm(span=signal, adjust=False).mean()
    return float(macd.iloc[-1]), float(sig.iloc[-1])

def _atr(prices_list, n=14, volumes=None):
    # approximate ATR using simple True Range with consecutive closes
    if len(prices_list) < n + 1:
        return None
    closes = np.array(list(prices_list))
    tr = np.abs(np.diff(closes))
    atr = np.mean(tr[-n:])
    return float(atr)

def _zscore(series_list, n=20):
    if len(series_list) < n:
        return None
    window = np.array(list(series_list)[-n:])
    mean = window.mean()
    std = window.std(ddof=0)
    if std == 0:
        return 0.0
    return float((series_list[-1] - mean) / std)

# single worker function that supports S1..S10
def strategy_worker(strategy_id, data_queue, shared_state, lock):
    """
    Launch as separate process per strategy.
    strategy_id: string "S1" .. "S10"
    """
    print(f"[{strategy_id}] started")
    prices = deque(maxlen=1000)
    volumes = deque(maxlen=1000)
    tick = 0
    last_action_tick = -999

    def try_order(side, qty, price):
        nonlocal last_action_tick, tick
        if tick - last_action_tick >= COOLDOWN:
            _send_order(strategy_id, side, qty, price, shared_state, lock)
            last_action_tick = tick

    while True:
        msg = data_queue.get()
        if msg == "STOP":
            print(f"[{strategy_id}] stopping")
            break

        price = float(msg.get('price', 0.0))
        vol = float(msg.get('volume', 1.0))
        prices.append(price)
        volumes.append(vol)
        tick += 1

        # Short aliases for convenience
        n = len(prices)
        last_price = price

        # -----------------------------
        # S1: SMA Crossover (fast/slow)
        # -----------------------------
        if strategy_id == "S1":
            fast_n = 5
            slow_n = 20
            if n >= slow_n:
                fast = _rolling_mean(prices, fast_n)
                slow = _rolling_mean(prices, slow_n)
                if fast is not None and slow is not None:
                    if fast > slow:
                        try_order('BUY', 10, last_price)
                    elif fast < slow:
                        try_order('SELL', 10, last_price)

        # -----------------------------
        # S2: RSI Reversal
        # -----------------------------
        elif strategy_id == "S2":
            rsi_n = 10
            if n >= rsi_n + 1:
                s = pd.Series(list(prices))
                delta = s.diff().fillna(0)
                up = delta.clip(lower=0).rolling(rsi_n).mean().iloc[-1]
                down = (-delta.clip(upper=0)).rolling(rsi_n).mean().iloc[-1]
                rs = up / (down if down != 0 else 1e-9)
                rsi = 100 - (100 / (1 + rs))
                # more sensitive thresholds
                if rsi < 35:
                    try_order('BUY', 8, last_price)
                elif rsi > 65:
                    try_order('SELL', 8, last_price)

        # -----------------------------
        # S3: Breakout Momentum
        # -----------------------------
        elif strategy_id == "S3":
            lookback = 12
            if n >= lookback:
                window = list(prices)[-lookback:]
                if last_price > max(window[:-1]):  # breakout relative to previous window
                    try_order('BUY', 12, last_price)
                elif last_price < min(window[:-1]):
                    try_order('SELL', 12, last_price)

        # -----------------------------
        # S4: VWAP Strategy
        # -----------------------------
        elif strategy_id == "S4":
            if n >= 3:
                pv = sum([p * v for p, v in zip(prices, volumes)])
                totv = sum(volumes)
                if totv > 0:
                    vwap = pv / totv
                    if last_price > vwap:
                        try_order('BUY', 6, last_price)
                    elif last_price < vwap:
                        try_order('SELL', 6, last_price)

        # -----------------------------
        # S5: MACD Trend (macd vs signal)
        # -----------------------------
        elif strategy_id == "S5":
            if n >= 35:  # needs at least slow period + signal
                macd_val, sig_val = _macd_vals(list(prices), fast=12, slow=26, signal=9)
                if macd_val is None:
                    continue
                if macd_val > sig_val:
                    try_order('BUY', 8, last_price)
                elif macd_val < sig_val:
                    try_order('SELL', 8, last_price)

        # -----------------------------
        # S6: Bollinger Bands Mean-Reversion
        # -----------------------------
        elif strategy_id == "S6":
            bb_n = 20
            if n >= bb_n:
                m = _rolling_mean(prices, bb_n)
                sdev = _rolling_std(prices, bb_n)
                upper = m + 2 * sdev
                lower = m - 2 * sdev
                # if price above upper -> sell (revert)
                if last_price > upper:
                    try_order('SELL', 10, last_price)
                # if price below lower -> buy (revert)
                elif last_price < lower:
                    try_order('BUY', 10, last_price)

        # -----------------------------
        # S7: ATR Volatility Breakout (size scaled by ATR)
        # -----------------------------
        elif strategy_id == "S7":
            atr_n = 14
            atr = _atr(list(prices), n=atr_n)
            lookback = 10
            if atr is not None and n >= lookback:
                window = list(prices)[-lookback:]
                if last_price > max(window[:-1]) + atr * 0.5:
                    qty = max(1, int((atr / max(1e-6, last_price)) * 1000))
                    try_order('BUY', qty, last_price)
                elif last_price < min(window[:-1]) - atr * 0.5:
                    qty = max(1, int((atr / max(1e-6, last_price)) * 1000))
                    try_order('SELL', qty, last_price)

        # -----------------------------
        # S8: Mean-reversion by rolling Z-score
        # -----------------------------
        elif strategy_id == "S8":
            z_n = 20
            if n >= z_n:
                z = _zscore(list(prices), n=z_n)
                # large positive z -> sell, large negative -> buy
                if z > 1.0:
                    try_order('SELL', 10, last_price)
                elif z < -1.0:
                    try_order('BUY', 10, last_price)

        # -----------------------------
        # S9: EMA 9/21 crossover
        # -----------------------------
        elif strategy_id == "S9":
            if n >= 21:
                ema9 = _ema(list(prices), 9)
                ema21 = _ema(list(prices), 21)
                if ema9 is None or ema21 is None:
                    continue
                if ema9 > ema21:
                    try_order('BUY', 8, last_price)
                elif ema9 < ema21:
                    try_order('SELL', 8, last_price)

        # -----------------------------
        # S10: Volume spike breakout
        # -----------------------------
        elif strategy_id == "S10":
            vol_n = 20
            if n >= vol_n:
                recent_vol = list(volumes)[-vol_n:]
                avg_vol = np.mean(recent_vol)
                if avg_vol == 0:
                    continue
                # spike = current vol > 2x average -> follow price move
                if vol > 2 * avg_vol:
                    # if price is rising vs previous close, buy, else sell
                    prev = list(prices)[-2] if n >= 2 else last_price
                    if last_price > prev:
                        try_order('BUY', 12, last_price)
                    elif last_price < prev:
                        try_order('SELL', 12, last_price)

        # occasional debug print for visibility
        if tick % 50 == 0:
            print(f"[{strategy_id}] tick={tick}, last_price={last_price}, n={n}")
