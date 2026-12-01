"""Time handling: hourly UTC index, local time, gas day, calendar."""
import datetime as dt

import numpy as np
import pandas as pd

from .config import GAS_DAY_START_HOUR, HDD_BASE, TZ


def hourly_index(start_utc, end_utc):
    return pd.date_range(start_utc, end_utc, freq="h", tz="UTC")


def gas_day(ts_utc):
    """Gas day (date) of each UTC timestamp: local time minus 6 h."""
    local = pd.DatetimeIndex(ts_utc).tz_convert(TZ).tz_localize(None)
    return (local - pd.Timedelta(hours=GAS_DAY_START_HOUR)).normalize()


def hour_of_gas_day(ts_utc):
    """0 = 06:00-07:00 local ... 23 = 05:00-06:00 local."""
    local = pd.DatetimeIndex(ts_utc).tz_convert(TZ)
    return np.asarray((local.hour - GAS_DAY_START_HOUR) % 24)


def gas_day_start_utc(day):
    """UTC timestamp of 06:00 local on a gas day."""
    return pd.Timestamp(day).replace(hour=GAS_DAY_START_HOUR).tz_localize(TZ).tz_convert("UTC")


def _easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(y, month, day)


def italian_holidays(years):
    out = set()
    for y in years:
        for m, d in [(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1),
                     (12, 8), (12, 25), (12, 26), (10, 10)]:  # 10 Oct: San Cetteo, Pescara
            out.add(pd.Timestamp(y, m, d))
        e = pd.Timestamp(_easter(y))
        out.add(e + pd.Timedelta(days=1))  # Easter Monday
    return out


def day_type(days):
    """0 weekday, 1 Saturday, 2 Sunday or holiday."""
    days = pd.DatetimeIndex(days)
    hol = italian_holidays(range(days.year.min(), days.year.max() + 1))
    dtp = np.where(days.dayofweek == 5, 1, np.where(days.dayofweek == 6, 2, 0))
    dtp[np.isin(days, list(hol))] = 2
    return dtp


def hdd(t):
    return np.maximum(0.0, HDD_BASE - np.asarray(t))


def daily_temperature(temp_hourly):
    """temp_hourly: DataFrame [timestamp_utc, temp_c] -> per gas day mean/min/max."""
    t = temp_hourly.copy()
    t["gas_day"] = gas_day(t["timestamp_utc"])
    d = t.groupby("gas_day")["temp_c"].agg(t_mean="mean", t_min="min", t_max="max")
    # effective temperature with building inertia
    d["t_eff"] = 0.6 * d["t_mean"] + 0.3 * d["t_mean"].shift(1).bfill() + 0.1 * d["t_mean"].shift(2).bfill()
    d["hdd"] = hdd(d["t_eff"])
    return d
