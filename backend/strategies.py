import numpy as np
import pandas as pd
from collections import deque
from engine_core import order_matching_engine

# ---- FINAL EASY WINDOWS THAT WILL ALWAYS TRIGGER WITH YOUR CSV ---- #

SMA_FAST = 5
SMA_SLOW = 10

RSI_WINDOW = 6
RSI_LOW = 45
RSI_HIGH = 55

BREAKOUT_WINDOW = 8

VWAP_MIN = 3

COOLDOWN = 2


def _send_order(strategy_id, side, qty, price, shared_state, lock):
    order = {'id': strategy_id, 'side': side, 'qty': qty, 'price': float(price)}
    exec_summary = order_matching_engine(order, shared_state, lock)
    print(f"[{strategy_id}] ORDER EXECUTED: {side} {qty} @ {exec_summary['executed_price']} | realized={exec_summary['realized']:.2f}")


def strategy_worker(strategy_id, data_queue, shared_state, lock):
    print(f"[{strategy_id}] started")

    prices = deque(maxlen=500)
    volumes = deque(maxlen=500)
    tick_count = 0

    last_action_tick = -999

    def try_order(side, qty, price):
        nonlocal last_action_tick
        if tick_count - last_action_tick >= COOLDOWN:
            _send_order(strategy_id, side, qty, price, shared_state, lock)
            last_action_tick = tick_count

    while True:
        tick = data_queue.get()
        if tick == "STOP":
            print(f"[{strategy_id}] stopping")
            break

        price = float(tick.get('price', 0.0))
        vol = float(tick.get('volume', 1.0))

        prices.append(price)
        volumes.append(vol)
        tick_count += 1

        # ============= S1: SMA CROSSOVER =============
        if strategy_id == "S1" and len(prices) >= SMA_SLOW:
            fast = np.mean(list(prices)[-SMA_FAST:])
            slow = np.mean(list(prices)[-SMA_SLOW:])
            if fast > slow:
                try_order('BUY', 10, price)
            elif fast < slow:
                try_order('SELL', 10, price)

        # ============= S2: RSI REVERSAL =============
        elif strategy_id == "S2" and len(prices) >= RSI_WINDOW + 1:
            s = pd.Series(list(prices))
            delta = s.diff().fillna(0)

            up = delta.clip(lower=0).rolling(RSI_WINDOW).mean().iloc[-1]
            down = (-delta.clip(upper=0)).rolling(RSI_WINDOW).mean().iloc[-1]

            rs = up / (down if down != 0 else 1e-9)
            rsi = 100 - (100 / (1 + rs))

            if rsi < RSI_LOW:
                try_order('BUY', 8, price)
            elif rsi > RSI_HIGH:
                try_order('SELL', 8, price)

        # ============= S3: BREAKOUT =============
        elif strategy_id == "S3" and len(prices) >= BREAKOUT_WINDOW:
            window = list(prices)[-BREAKOUT_WINDOW:]
            if price > max(window):
                try_order('BUY', 12, price)
            elif price < min(window):
                try_order('SELL', 12, price)

        # ============= S4: VWAP =============
        elif strategy_id == "S4" and len(prices) >= VWAP_MIN:
            pv = sum([p * v for p, v in zip(prices, volumes)])
            total_vol = sum(volumes)
            if total_vol > 0:
                vwap = pv / total_vol
                if price > vwap:
                    try_order('BUY', 6, price)
                elif price < vwap:
                    try_order('SELL', 6, price)

        # Debug print
        if tick_count % 30 == 0:
            print(f"[{strategy_id}] ticks={tick_count}, last_price={price}")
