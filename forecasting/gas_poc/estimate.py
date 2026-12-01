"""Steps 1-2: past-hour consumption estimates per GR and MP customer.

Step 1. Daily volume per node = sum of the daily readings of the customers assigned to it,
        plus annual consumption x standard profile share for customers without readings.
Step 2. Days -> hours with the *shape* of the Re.Mi. inflow after removing the
        hourly-metered customers. Only the shape: the daily level stays that of the meters,
        so leakage is never absorbed into consumption. The same (common) shape is used for every
        GR; the customer-mix scenarios in shapes.py only set the allocation margin.
"""
import numpy as np
import pandas as pd

from . import shapes, tisg
from .timeutil import daily_temperature, gas_day, hour_of_gas_day

SHAPE_K = 0   # common shape for the estimate; the mix scenarios feed only the allocation margin


def daily_volumes(inp):
    cust, rd = inp["customers"], inp["daily_readings"]
    dtemp = daily_temperature(inp["temp"])
    days = dtemp.index

    metered = (rd.merge(cust[["pdr_id", "gr_id"]], on="pdr_id")
               .groupby(["gr_id", "gas_day"])["volume_sm3"].sum().unstack(0)
               .reindex(days))

    prof = {}
    for (gr, code), g in cust[~cust["daily_metered"]].groupby(["gr_id", "profile_code"]):
        share = tisg.daily_share(code, days, actual_hdd=dtemp["hdd"].values)
        key = (gr, shapes.group_of(code))
        prof[key] = prof.get(key, 0) + g["annual_consumption_sm3"].sum() * share
    prof_g = pd.DataFrame(prof, index=days)
    prof_g.columns = pd.MultiIndex.from_tuples(prof_g.columns)
    profiled = prof_g.T.groupby(level=0).sum().T

    daily = metered.add(profiled, fill_value=0)
    share_profiled = (profiled / daily).mean()  # how much of each GR rests on standard profiles

    mpd = inp["mp_daily"].pivot(index="gas_day", columns="node_id", values="volume_sm3").reindex(days)
    daily = pd.concat([daily, mpd], axis=1)
    daily.index.name = "gas_day"
    return daily, share_profiled, prof_g


def hourly_shape(inp):
    """Share of each hour in its gas day, from Re.Mi. inflow minus hourly-metered customers."""
    remi = inp["remi"].set_index("timestamp_utc")["flow_sm3h"]
    mph = inp["mp_hourly"].pivot(index="timestamp_utc", columns="node_id", values="flow_sm3h")
    resid = (remi - mph.sum(axis=1)).clip(lower=0)
    gd = gas_day(resid.index)
    share = resid / resid.groupby(gd).transform("sum")
    return pd.DataFrame({"timestamp_utc": resid.index, "gas_day": gd, "share": share.values})


def node_mix(gdaily, days):
    """Per day: mix shape (24) per daily-volume node and for all of them together."""
    wk = shapes.weekend_flag(days)
    nodes = list(dict.fromkeys(gdaily.columns.get_level_values(0)))
    out = {}
    for j, d in enumerate(days):
        ref = {g: shapes.REF[(g, wk[j])] for g in shapes.GROUPS}
        row = gdaily.loc[d]
        tot = {g: 0.0 for g in shapes.GROUPS}
        mixes = {}
        for n in nodes:
            v = {g: float(row.get((n, g), 0.0)) for g in shapes.GROUPS}
            s = sum(v.values()) or 1.0
            mixes[n] = sum(v[g] / s * ref[g] for g in shapes.GROUPS)
            for g in shapes.GROUPS:
                tot[g] += v[g]
        T = sum(tot.values()) or 1.0
        mixes["__net__"] = sum(tot[g] / T * ref[g] for g in shapes.GROUPS)
        out[d] = mixes
    return out


def distribute(daily, shape, mixes, ks=(0, 1, 2)):
    """Hourly values per daily-volume node for each shape scenario k. Returns {k: DataFrame}."""
    ts = pd.DatetimeIndex(shape["timestamp_utc"])
    gd = pd.DatetimeIndex(shape["gas_day"])
    hod = hour_of_gas_day(ts)
    common = shape["share"].values
    res = {k: pd.DataFrame(index=ts, columns=daily.columns, dtype=float) for k in ks}
    pos = pd.Series(np.arange(len(ts))).groupby(gd).apply(list)
    for d, idx in pos.items():
        idx = np.array(idx)
        if d not in mixes or not np.isfinite(common[idx]).all():
            continue
        m = mixes[d]
        for n in daily.columns:
            dv = daily.at[d, n]
            for k in ks:
                s = shapes.apply(common[idx], hod[idx], m[n], m["__net__"], k) if k else common[idx] / common[idx].sum()
                res[k].iloc[idx, res[k].columns.get_loc(n)] = dv * s
    return res


def past_hour_estimates(inp, return_variants=False):
    daily, share_profiled, prof_g = daily_volumes(inp)
    shape = hourly_shape(inp)
    gdaily = shapes.group_daily(inp, daily, prof_g)
    mixes = node_mix(gdaily, daily.index)
    variants = distribute(daily, shape, mixes)
    est = variants[SHAPE_K].copy()
    mph = inp["mp_hourly"].pivot(index="timestamp_utc", columns="node_id", values="flow_sm3h")
    est = est.join(mph)
    est.index.name = "timestamp_utc"
    out = (est, daily, shape, share_profiled)
    if return_variants:
        return out + (variants, gdaily, mixes)
    return out
