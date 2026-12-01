"""P10 / P90 as P50 + margin calibrated on recent forecast errors.

GRs and daily-metered MP customers: no hourly truth exists per node, so the errors are taken
at network level (sum of these nodes vs the sum of their past-hour estimates), as relative
errors, and the same relative margin is applied to every node (proportional sharing).
Hourly-metered MP customers: their own absolute errors.

Errors are grouped by temperature band of the target day and by block of hours, using only
issues whose targets were already observed at issue time (no look-ahead).
`banded=False` gives the comparison case without temperature bands.
"""
import numpy as np
import pandas as pd

from . import config as C
from .timeutil import hour_of_gas_day

BLOCKS = np.array([0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 0])
# 0 morning 06-10, 1 day 10-16, 2 evening 16-23, 3 night 23-05 (+05-06 with morning)


def temp_band(t):
    lo, hi = C.TEMP_BANDS
    return np.where(t < lo, 0, np.where(t < hi, 1, 2))


def _quantiles(err, groups, cur_groups, banded):
    q_lo, q_hi = C.QUANTILES
    out = np.zeros((len(cur_groups), 2))
    for k, (b, blk) in enumerate(cur_groups):
        sel = (groups[:, 1] == blk) & ((groups[:, 0] == b) if banded else True)
        e = err[sel]
        if len(e) < C.MARGIN_MIN_SAMPLES:
            e = err[groups[:, 1] == blk]
        if len(e) == 0:
            e = err
        out[k] = np.quantile(e, [q_lo, q_hi]) if len(e) else (0, 0)
    return out


def add_margins(f, est, daily_nodes, dtemp, banded=True, tag=""):
    f = f.copy()
    f["band"] = temp_band(dtemp["t_mean"].reindex(f["target"]).values)
    f["block"] = BLOCKS[hour_of_gas_day(f["timestamp_utc"])]
    is_daily = f["node"].isin(daily_nodes)

    # network-level relative errors for the daily-volume nodes
    net = f[is_daily].groupby(["issue", "lead", "timestamp_utc", "target", "band", "block"], as_index=False)["p50"].sum()
    net["actual"] = est[daily_nodes].sum(axis=1).reindex(net["timestamp_utc"]).values
    net["err"] = net["actual"] / net["p50"] - 1

    lo_col, hi_col = f"p10{tag}", f"p90{tag}"
    f[lo_col], f[hi_col] = np.nan, np.nan
    W = pd.Timedelta(days=C.MARGIN_WINDOW_DAYS)

    mp_err = {}
    for n in f.loc[~is_daily, "node"].unique():
        m = f[f["node"] == n].copy()
        m["err"] = est[n].reindex(m["timestamp_utc"]).values - m["p50"]
        mp_err[n] = m

    for i in f["issue"].unique():
        past = net[(net["issue"] >= i - W) & (net["issue"] < i) & (net["target"] < i)]
        cur = (f["issue"] == i)
        # daily-volume nodes: relative margin
        cd = cur & is_daily
        keys = list(zip(f.loc[cd, "band"], f.loc[cd, "block"]))
        uk = sorted(set(keys))
        qs = _quantiles(past["err"].values, past[["band", "block"]].values, uk, banded)
        qmap = dict(zip(uk, qs))
        q = np.array([qmap[k] for k in keys])
        p50 = f.loc[cd, "p50"].values
        f.loc[cd, lo_col] = p50 * (1 + q[:, 0])
        f.loc[cd, hi_col] = p50 * (1 + q[:, 1])
        # hourly-metered customers: absolute margin, by band only
        for n, m in mp_err.items():
            p = m[(m["issue"] >= i - W) & (m["issue"] < i) & (m["target"] < i)]
            cm = cur & (f["node"] == n)
            keys = list(zip(f.loc[cm, "band"], np.zeros(cm.sum(), int)))
            uk = sorted(set(keys))
            qs = _quantiles(p["err"].values, np.c_[p["band"].values, np.zeros(len(p), int)], uk, banded)
            qmap = dict(zip(uk, qs))
            q = np.array([qmap[k] for k in keys])
            p50 = f.loc[cm, "p50"].values
            f.loc[cm, lo_col] = np.clip(p50 + q[:, 0], 0, None)
            f.loc[cm, hi_col] = p50 + q[:, 1]
    return f
