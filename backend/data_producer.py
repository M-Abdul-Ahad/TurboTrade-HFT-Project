# data_producer.py
import time
import pandas as pd
import yfinance as yf

def run_producer_queue(data_queue, mode='test', csv_path='data/historical_data.csv', realtime_symbol='BTC-USD', interval_sec=0.2):
    """
    mode: 'test' -> replay CSV; 'realtime' -> use yfinance to stream (best-effort)
    interval_sec: sleep between ticks (controls speed)
    """
    if mode == 'test':
        # 🔹 Keep only a minimal startup message
        print(f"[Producer] Loading CSV: {csv_path}")
        
        df = pd.read_csv(csv_path)

        # expected columns: timestamp, price, volume
        for _, r in df.iterrows():
            tick = {
                'timestamp': r.get('timestamp'),
                'price': float(r['price']),
                'volume': float(r.get('volume', 1))
            }


            data_queue.put(tick)
            time.sleep(interval_sec)

    else:
        print(f"[Producer] Realtime mode: streaming {realtime_symbol}")

        while True:
            df = yf.download(realtime_symbol, period="1d", interval="1m")
            if not df.empty:
                latest = df.iloc[-1]
                tick = {
                    'timestamp': latest.name,
                    'price': float(latest['Close']),
                    'volume': float(latest.get('Volume', 1))
                }


                data_queue.put(tick)

            time.sleep(interval_sec)

    # Send STOP signals to 10 strategies
    for _ in range(10):
        data_queue.put("STOP")

    print("[Producer] Finished (sent STOPs)")
