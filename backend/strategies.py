# strategies.py
from engine_core import order_matching_engine
import pandas as pd
import numpy as np
from collections import deque

def strategy_worker(strategy_id, data_queue, shared_state, lock):
    print(f"🚀 Strategy {strategy_id} started")

    # Buffers for indicators
    prices = deque(maxlen=200)

    # VWAP components
    cumulative_pv = 0
    cumulative_vol = 0

    while True:
        tick = data_queue.get()
        if tick == "STOP":
            print(f"🛑 Strategy {strategy_id} stopped")
            break

        price = tick["price"]
        volume = tick.get("volume", 1)

        prices.append(price)

        # Update VWAP values
        cumulative_pv += price * volume
        cumulative_vol += volume

        # -------------------------
        # APPLY REAL STRATEGY LOGIC
        # -------------------------

        # STRATEGY 1: SMA CROSSOVER
        if strategy_id == "S1":
            if len(prices) > 50:
                fast_sma = np.mean(list(prices)[-10:])
                slow_sma = np.mean(list(prices)[-50:])
                if fast_sma > slow_sma:
                    order_matching_engine({"id": strategy_id, "amount": 20}, shared_state, lock)
                    print(f"[S1] BUY: Fast SMA crossed above Slow SMA")

        # STRATEGY 2: RSI REVERSAL
        elif strategy_id == "S2":
            if len(prices) > 20:
                series = pd.Series(prices)
                delta = series.diff()
                gain = delta.where(delta > 0, 0).rolling(14).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
                rs = gain / loss if loss.mean() != 0 else 0
                rsi = 100 - (100 / (1 + rs))

                if rsi < 30:
                    print(f"[S2] BUY: RSI < 30")
                    order_matching_engine({"id": strategy_id, "amount": 15}, shared_state, lock)
                elif rsi > 70:
                    print(f"[S2] SELL: RSI > 70")
                    order_matching_engine({"id": strategy_id, "amount": -15}, shared_state, lock)

        # STRATEGY 3: BREAKOUT STRATEGY
        elif strategy_id == "S3":
            if len(prices) > 30:
                recent = list(prices)[-20:]
                if price > max(recent):
                    print(f"[S3] BUY BREAKOUT")
                    order_matching_engine({"id": strategy_id, "amount": 25}, shared_state, lock)
                elif price < min(recent):
                    print(f"[S3] SELL BREAKDOWN")
                    order_matching_engine({"id": strategy_id, "amount": -25}, shared_state, lock)

        # STRATEGY 4: VWAP STRATEGY
        elif strategy_id == "S4":
            if cumulative_vol != 0:
                vwap = cumulative_pv / cumulative_vol
                if price > vwap:
                    print(f"[S4] BUY: price > VWAP")
                    order_matching_engine({"id": strategy_id, "amount": 10}, shared_state, lock)
                elif price < vwap:
                    print(f"[S4] SELL: price < VWAP")
                    order_matching_engine({"id": strategy_id, "amount": -10}, shared_state, lock)

        print(f"[{strategy_id}] Tick: {price} | Prices stored: {len(prices)}")
