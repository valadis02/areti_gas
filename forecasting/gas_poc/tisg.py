"""Standard load profiles for customers without daily readings (step 1 fallback).

Profile codes follow ARERA TISG (resolution 148/2019, Tables 1-3): use category + climate
zone + withdrawal class, e.g. C3D1, C2X1, T2D3.
  category  C1 heating, C2 cooking / hot water, C3 heating + cooking / hot water,
            C4 cooling, C5 cooling + heating, T1 technological, T2 technological + heating
  class     1 = 7 days a week, 2 = 6 days (no Sundays / holidays), 3 = 5 days (no weekends / holidays)
Pescara is in climate zone D.

STAND-IN. TISG publishes, per profile code, the share of the annual consumption on each day.
Those tables are not loaded yet. Until they are, the daily share is built the same way:
a constant part plus a heating part proportional to normal-climate heating degree-days,
optionally corrected with the actual temperature (as TISG does with W_kr), times a
day-of-week factor from the withdrawal class. Replace `daily_share` with a lookup in the
ARERA tables; the interface stays.
"""
import numpy as np
import pandas as pd

from .config import HDD_BASE
from .timeutil import day_type

# category -> fraction of the annual volume that is heating (stand-in values)
HEAT_FRACTION = {"C1": 0.80, "C2": 0.05, "C3": 0.70, "C4": 0.0, "C5": 0.40, "T1": 0.05, "T2": 0.55}
# withdrawal class -> factor for (weekday, Saturday, Sunday/holiday) (stand-in values)
CLASS_DAYFAC = {"1": (1.00, 1.04, 1.07), "2": (1.00, 0.80, 0.30), "3": (1.00, 0.55, 0.25)}


def parse(code):
    """'C3D1' -> ('C3', 'D', '1'); 'C2X1' -> ('C2', 'X', '1')."""
    code = str(code).strip().upper()
    return code[:2], code[2:-1] or "X", code[-1]


def normal_hdd(days):
    """Normal-climate HDD for Pescara by day of year (smooth seasonal mean)."""
    doy = pd.DatetimeIndex(days).dayofyear.values
    t_norm = 15.6 - 8.6 * np.cos(2 * np.pi * (doy - 20) / 365.25)
    return np.maximum(0.0, HDD_BASE - t_norm)


def daily_share(profile_code, days, actual_hdd=None):
    """Share of annual consumption on each gas day (sums to ~1 over a normal year).

    With actual_hdd, the heating part is rescaled by actual/normal HDD (temperature correction).
    """
    cat, _zone, cls = parse(profile_code)
    heat_frac = HEAT_FRACTION.get(cat, 0.5)
    dayfac = CLASS_DAYFAC.get(cls, CLASS_DAYFAC["1"])
    days = pd.DatetimeIndex(days)
    nh_year = normal_hdd(pd.date_range("2001-01-01", "2001-12-31")).sum()
    h = normal_hdd(days) if actual_hdd is None else np.asarray(actual_hdd)
    base = (1 - heat_frac) / 365.0
    heat = heat_frac * h / nh_year
    return (base + heat) * np.array(dayfac)[day_type(days)]
