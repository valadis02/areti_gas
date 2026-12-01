# ADMS-Gas PoC: ICCS demand forecasting, mini pipeline

End-to-end prototype of the forecasting service in the joint concept document, on synthetic
data shaped like what Areti is expected to deliver. When the real data arrives it goes into
`data/` with the same file layout and `python run.py` runs unchanged.

```
pip install pandas numpy lightgbm scikit-learn tabulate
python run.py --synthetic     # generate synthetic data, then run everything (~1.5 min)
python run.py                 # run on whatever is in data/
```

## What it does

| Step | File | What |
|---|---|---|
| 1 | `estimate.py` | Daily volume per GR = sum of daily meter readings of its customers + annual consumption x standard profile for customers without readings |
| 2 | `estimate.py` | Days to hours with the shape (not the level) of the Re.Mi. inflow minus the hourly-metered MP customers. Output: past-hour estimates for INESC TEC |
| 3 | `forecast.py` | 48 h forecast (gas day i and i+1), issued 06:00 of day i with data to day i-1. LightGBM on daily volume + LightGBM hourly shape (one shape for all GRs); one LightGBM per hourly-metered MP customer. Monthly retraining, replay over history |
| P10/P90 | `margins.py` | P50 + margin from the errors of the last 42 days, by temperature band and block of hours. Errors at network level, shared to GRs in proportion |
| Allocation margin | `shapes.py` | Customer mix per GR from TISG profile codes. Mostly homes: flat ±20% (`config.FLAT_ALLOC_MARGIN`). Over 30% businesses, or a single daily-metered customer: spread of 3 hourly-shape scenarios and `reliability = low` in the output. Combined with the forecast margin as root sum of squares |
| Benchmarks | `evaluate.py` | Profile-based estimate, same hour last week |
| Output | `output.py` | CSV / JSON in the format we propose to INESC TEC |
| All in one | `pipeline.py` | `build()`: inputs to forecasts with margins, used by `run.py` and the OET service |

## Input files (`data/`), the format we expect from Areti

| File | Columns |
|---|---|
| `nodes.csv` | node_id, node_type (GR / MP), metering (hourly / daily) |
| `customers.csv` | pdr_id, gr_id, category, profile_code, annual_consumption_sm3, daily_metered |
| `daily_readings.csv` | pdr_id, gas_day, volume_sm3 |
| `mp_hourly.csv` | timestamp_utc, node_id, flow_sm3h (hourly-metered MP customers) |
| `mp_daily.csv` | node_id, gas_day, volume_sm3 (daily-metered MP customers) |
| `remi_hourly.csv` | timestamp_utc, flow_sm3h |
| `temperature_hourly.csv` | timestamp_utc, temp_c (`fetch_temperature.py` gets the real one from Open-Meteo) |

## Output files (`outputs/`)

- `forecasts_48h.csv`: issue_time, node_id, node_type, gas_day, lead_day, timestamp_local, timestamp_utc, p10, p50, p90, unit (Sm3/h), quantity, reliability (normal / low). One row per node and hour; timestamps are the start of the hour, local with UTC offset plus UTC, so 23/25-hour DST gas days are unambiguous.
- `past_hour_estimates.csv`: node_id, node_type, gas_day, timestamp_local, timestamp_utc, value, unit, quantity, source (measured / estimated).
- `forecast_example.json`: one forecast run as a message (written by `run.py`, not tracked in git).
- `results.md`: evaluation (written by `run.py`, not tracked in git).

## Stand-ins and limits

- **Synthetic data.** 1 Re.Mi., 6 GRs (~2,400 customers, 70 % with daily readings), 3 MP customers, ~1.8 % leakage, 3 heating seasons. It shows the pipeline works, not how well it will do in Pescara.
- **Temperature** is synthetic (Pescara-like climate). Real: `fetch_temperature.py`.
- **Allocation margin** (`shapes.py`): the ±20% for GRs of homes is an agreed starting value, not a measurement. For GRs with many businesses the common hourly shape misses their peak and no margin fixes it (synthetic: P90 exceeded 28-31% of peak hours); they are flagged `reliability = low`. Hourly data for a sample of customers per group, or for one GR, would let us size both.
- **TISG profiles** (`tisg.py`) are a stand-in built the same way (constant + normal-climate HDD + temperature correction). Replace with the ARERA tables (TISG 148/2019, art. 5-7, tables 1-3).
- **Replay** uses measured temperature instead of weather forecasts, so accuracy is optimistic.
- `data_truth/` exists only for synthetic data: the true hourly consumption per GR and the leakage.
