"""Shared settings for the ADMS-Gas forecasting mini pipeline."""
from pathlib import Path

TZ = "Europe/Rome"            # Areti local time; outputs carry the UTC offset
GAS_DAY_START_HOUR = 6         # gas day runs 06:00 -> 06:00 local
HDD_BASE = 18.0                # base temperature for heating degree-days (C)

# Synthetic history: three heating seasons
START_UTC = "2023-10-01 04:00"  # = 06:00 local (CEST) on 1 Oct 2023
END_UTC = "2026-10-01 03:00"

FIRST_FORECAST_DAY = "2024-10-01"  # first issue: one full year of history before it
TEST_START = "2025-10-01"          # evaluation year (third heating season)
RETRAIN_EVERY_DAYS = 28
HORIZON_DAYS = 2                   # 48 h: gas day i and i+1 (Areti comment, 1 Dec)

# Calibrated margin
MARGIN_WINDOW_DAYS = 42            # how far back errors are taken
MARGIN_MIN_SAMPLES = 60            # below this, fall back to all temperature bands
TEMP_BANDS = (8.0, 14.0)           # daily mean temp: cold < 8 <= mild < 14 <= warm
QUANTILES = (0.10, 0.90)

# Allocation margin per GR (shapes.py)
FLAT_ALLOC_MARGIN = 0.20     # +/- relative margin for GRs with mostly homes (agreed starting value, to tune with hourly data)
LOW_RELIABILITY_COM_SHARE = 0.30   # above this share of business customers the hourly shape is not trusted

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"          # Areti-like inputs (synthetic for now)
TRUTH = ROOT / "data_truth"   # hidden truth, exists only for synthetic data
OUT = ROOT / "outputs"
SEED = 7
