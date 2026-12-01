"""Steps 1-2: past-hour consumption estimates per GR and MP customer.

Step 1. Daily volume per node = sum of the daily readings of the customers assigned to it,
        plus annual consumption x standard profile share for customers without readings.
Step 2. Days -> hours with the *shape* of the Re.Mi. inflow after removing the
        hourly-metered customers. Only the shape: the daily level stays that of the meters,
        so leakage is never absorbed into consumption.
"""
import numpy as np
import pandas as pd

from . import tisg
from .timeutil import daily_temperature, gas_day


def daily_volumes(inp):
    cust, rd = inp["customers"], inp["daily_readings"]
    dtemp = daily_temperature(inp["temp"])
    days = dtemp.index

    metered = (rd.merge(cust[["pdr_id", "gr_id"]], on="pdr_id")
               .groupby(["gr_id", "gas_day"])["volume_sm3"].sum().unstack(0)
               .reindex(days))

    prof = []
    for (gr, code), g in cust[~cust["daily_metered"]].groupby(["gr_id", "profile_code"]):
        share = tisg.daily_share(code, days, actual_hdd=dtemp["hdd"].values)
        prof.append(pd.Series(g["annual_consumption_sm3"].sum() * share, index=days, name=gr))
    profiled = pd.concat(prof, axis=1).T.groupby(level=0).sum().T.reindex(days)

    daily = metered.add(profiled, fill_value=0)
    share_profiled = (profiled / daily).mean()  # how much of each GR rests on standard profiles

    mpd = inp["mp_daily"].pivot(index="gas_day", columns="node_id", values="volume_sm3").reindex(days)
    daily = pd.concat([daily, mpd], axis=1)
    daily.index.name = "gas_day"
    return daily, share_profiled


def hourly_shape(inp):
    """Share of each hour in its gas day, from Re.Mi. inflow minus hourly-metered customers."""
    remi = inp["remi"].set_index("timestamp_utc")["flow_sm3h"]
    mph = inp["mp_hourly"].pivot(index="timestamp_utc", columns="node_id", values="flow_sm3h")
    resid = (remi - mph.sum(axis=1)).clip(lower=0)
    gd = gas_day(resid.index)
    share = resid / resid.groupby(gd).transform("sum")
    return pd.DataFrame({"timestamp_utc": resid.index, "gas_day": gd, "share": share.values})


def past_hour_estimates(inp):
    daily, share_profiled = daily_volumes(inp)
    shape = hourly_shape(inp)
    daily_nodes = list(daily.columns)
    est = pd.DataFrame({"timestamp_utc": shape["timestamp_utc"]})
    dv = daily.reindex(shape["gas_day"]).values
    for j, n in enumerate(daily_nodes):
        est[n] = dv[:, j] * shape["share"].values
    mph = inp["mp_hourly"].pivot(index="timestamp_utc", columns="node_id", values="flow_sm3h")
    est = est.set_index("timestamp_utc").join(mph)
    est.index.name = "timestamp_utc"
    return est, daily, shape, share_profiled
