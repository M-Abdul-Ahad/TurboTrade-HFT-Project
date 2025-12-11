# data_producer.py
import pandas as pd
import time

def run_producer(data_queue):
    df = pd.read_csv("data/historical_data.csv")

    print("\n📡 Streaming Historical Data...\n")

    for _, row in df.iterrows():
        tick = {
            "price": row["price"],
            "volume": row.get("volume", 1)
        }

        print(f"[Producer] Tick → {tick}")
        data_queue.put(tick)

        time.sleep(0.2)  # slow speed for testing

    # Stop all 4 strategies
    for _ in range(4):
        data_queue.put("STOP")

    print("\n📡 Producer Finished")
