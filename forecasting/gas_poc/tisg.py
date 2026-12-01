"""Standard load profiles for customers without daily readings (step 1 fallback).

STAND-IN. ARERA TISG (resolution 148/2019, art. 5-7, tables 1-3) publishes, for each profile
code and climate zone, the share of the annual consumption that falls on each day. Those
tables are not loaded here yet. Until they are, the daily share is built the same way the
standard profiles are: a constant part plus a heating part proportional to *normal-climate*
heating degree-days, plus an optional correction with the actual temperature (as TISG does
with W_kr). Replace `daily_share` with a lookup in the ARERA tables; the interface stays.
"""
import numpy as np
import pandas as pd

from .config import HDD_BASE
from .timeutil import day_type

# profile code -> (fraction of annual volume that is heating, day-type factors)
PROFILE = {
    "C1": (0.70, (1.00, 1.04, 1.07)),   # residential, heating
    "C2": (0.05, (1.00, 1.10, 1.15)),   # residential, cooking / hot water
    "T2": (0.55, (1.00, 0.60, 0.30)),   # commercial, heating
}


def normal_hdd(days):
    """Normal-climate HDD for Pescara by day of year (smooth seasonal mean)."""
    doy = pd.DatetimeIndex(days).dayofyear.values
    t_norm = 15.6 - 8.6 * np.cos(2 * np.pi * (doy - 20) / 365.25)
    return np.maximum(0.0, HDD_BASE - t_norm)


def daily_share(profile_code, days, actual_hdd=None):
    """Share of annual consumption on each gas day (sums to ~1 over a normal year).

    With actual_hdd, the heating part is rescaled by actual/normal HDD (temperature correction).
    """
    heat_frac, dayfac = PROFILE[profile_code]
    days = pd.DatetimeIndex(days)
    year_days = pd.date_range("2001-01-01", "2001-12-31")
    nh_year = normal_hdd(year_days).sum()
    nh = normal_hdd(days)
    h = nh if actual_hdd is None else np.asarray(actual_hdd)
    base = (1 - heat_frac) / 365.0
    heat = heat_frac * h / nh_year
    df = np.array(dayfac)[day_type(days)]
    return (base + heat) * df
