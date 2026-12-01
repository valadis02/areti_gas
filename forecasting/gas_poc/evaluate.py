"""Benchmarks and metrics.

Point accuracy is reported against the observable past-hour estimates (what we can do with
real data) and, for synthetic data only, against the hidden truth per GR.
"""
import numpy as np
import pandas as pd

from . import config as C, tisg
from .timeutil import daily_temperature, day_type, gas_day, hour_of_gas_day


def benchmark_week(f, est):
    """Same hour of the same day last week (observable estimate)."""
    lag = f["timestamp_utc"] - pd.Timedelta(hours=168)
    vals = est.stack().rename("v")
    idx = pd.MultiIndex.from_arrays([lag, f["node"]])
    return vals.reindex(idx).values


def benchmark_profile(f, inp, est, shape, daily_nodes):
    """Standard profiles for every customer (no meter readings) x average historical hourly shape.
    Nodes without a profile (MP customers) fall back to last week."""
    cust = inp["customers"]
    dtemp = daily_temperature(inp["temp"])
    days = dtemp.index
    prof = {}
    for gr, g in cust.groupby("gr_id"):
        tot = np.zeros(len(days))
        for code, gg in g.groupby("profile_code"):
            tot += gg["annual_consumption_sm3"].sum() * tisg.daily_share(code, days, dtemp["hdd"].values)
        prof[gr] = pd.Series(tot, index=days)
    sh = shape.copy()
    sh["dtype"] = day_type(sh["gas_day"])
    sh["h"] = hour_of_gas_day(sh["timestamp_utc"])
    mean_shape = sh[sh["gas_day"] < pd.Timestamp(C.FIRST_FORECAST_DAY)].groupby(["dtype", "h"])["share"].mean()

    out = benchmark_week(f, est)
    is_prof = f["node"].isin(prof.keys()).values
    ff = f[is_prof]
    dt = day_type(ff["target"])
    h = hour_of_gas_day(ff["timestamp_utc"])
    s = mean_shape.reindex(pd.MultiIndex.from_arrays([dt, h])).values
    dv = np.array([prof[n].get(t, np.nan) for n, t in zip(ff["node"], ff["target"])])
    out = out.copy()
    out[is_prof] = dv * s
    return out


def nmae(pred, actual):
    ok = np.isfinite(pred) & np.isfinite(actual)
    return np.abs(pred[ok] - actual[ok]).mean() / actual[ok].mean()


def point_table(f, est, truth, cols):
    rows = []
    for (lead, node), g in f.groupby(["lead", "node"]):
        obs = est[node].reindex(g["timestamp_utc"]).values
        tru = truth[node].reindex(g["timestamp_utc"]).values if truth is not None else None
        r = {"lead": lead, "node": node}
        for c in cols:
            r[f"{c} vs est"] = nmae(g[c].values, obs)
            if tru is not None:
                r[f"{c} vs true"] = nmae(g[c].values, tru)
        rows.append(r)
    # network: all nodes together
    for lead, g in f.groupby("lead"):
        s = g.groupby("timestamp_utc")[cols].sum()
        obs = est.sum(axis=1).reindex(s.index).values
        r = {"lead": lead, "node": "NETWORK"}
        for c in cols:
            r[f"{c} vs est"] = nmae(s[c].values, obs)
            if truth is not None:
                r[f"{c} vs true"] = nmae(s[c].values, truth[est.columns].sum(axis=1).reindex(s.index).values)
        rows.append(r)
    return pd.DataFrame(rows)


def interval_table(f, ref, tags):
    """Exceedance of the upper value and coverage of the band, against `ref` (truth or estimate).
    Peak hours are defined from the forecast (top 10 % of P50 per node), not from the outcome."""
    f = f.copy()
    f["actual"] = ref.stack().reindex(pd.MultiIndex.from_arrays([f["timestamp_utc"], f["node"]])).values
    f["peak"] = f.groupby("node")["p50"].transform(lambda x: x >= x.quantile(0.9))
    rows = []
    for tag in tags:
        lo, hi = f[f"p10{tag}"], f[f"p90{tag}"]
        exc = f["actual"] > hi
        cov = (f["actual"] >= lo) & (f["actual"] <= hi)
        width = (hi - lo) / f["p50"]
        for name, sel in [("all hours", slice(None)), ("cold days (<8C)", f["band"] == 0),
                          ("forecast peak hours", f["peak"]), ("cold peak hours", (f["band"] == 0) & f["peak"])]:
            g = f.loc[sel] if not isinstance(sel, slice) else f
            rows.append({"margin": {"_fc": "forecast only (before)", "": "+ allocation (after)"}.get(tag, tag), "subset": name, "n": len(g),
                         "P90 exceeded (target 10%)": exc.loc[g.index].mean(),
                         "P10-P90 coverage (target 80%)": cov.loc[g.index].mean(),
                         "band width / P50": width.loc[g.index].median()})
    return pd.DataFrame(rows)
