"""Download hourly 2 m temperature for Pescara from Open-Meteo (ERA5 archive, free, no key)
and write it in the pipeline's format: data/temperature_hourly.csv [timestamp_utc, temp_c].

    python fetch_temperature.py 2023-10-01 2026-09-30
"""
import sys
import json
import urllib.request

import pandas as pd

LAT, LON = 42.46, 14.21  # Pescara

start, end = sys.argv[1], sys.argv[2]
url = ("https://archive-api.open-meteo.com/v1/archive"
       f"?latitude={LAT}&longitude={LON}&start_date={start}&end_date={end}"
       "&hourly=temperature_2m&timezone=UTC")
with urllib.request.urlopen(url, timeout=60) as r:
    h = json.load(r)["hourly"]
df = pd.DataFrame({"timestamp_utc": pd.to_datetime(h["time"], utc=True), "temp_c": h["temperature_2m"]})
df.to_csv("data/temperature_hourly.csv", index=False)
print(df.describe())
