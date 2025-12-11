import pandas as pd

src = r"C:\Users\ABDUL AHAD\Downloads\BTCUSDT-1m-2025-11\BTCUSDT-1m-2025-11.csv"
dst = r"C:\Users\ABDUL AHAD\Desktop\University\Semester 6\PDC\TurboTrade-HFT-Project\backend\data\historical_data.csv"

df = pd.read_csv(src, header=None)

df_clean = pd.DataFrame({
    "timestamp": pd.to_datetime(df[0], unit='us'),  # MICROSECONDS
    "price": df[4],                                  # CLOSE
    "volume": df[5],                                 # VOLUME
})

df_clean.to_csv(dst, index=False)

print("✔ Clean CSV saved to:", dst)
