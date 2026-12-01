"""Hourly shape per GR from its customer mix, and the allocation margin.

Step 2 spreads each GR's daily volume over the hours with the shape of the Re.Mi. inflow
(minus the hourly-metered customers). That shape is the network average. A GR with many
shops has a different day than one with only homes, and nothing measures it.

Here:
1. Customers are grouped from their TISG profile code: RES (civil use, 7-day class) and COM
   (technological use T1/T2, or 6/5-day classes 2/3).
2. Reference hourly shapes per group (STAND-IN, see REF below) give each GR a mix shape.
   Scenario k: GR hourly share = network share x (mix shape of the GR / mix shape of the
   network)^k, renormalised over the day. The network shape is kept; GRs move around it.
   On synthetic data the mix-adjusted shape (k = 1) helped GRs with many shops but hurt
   residential ones, because the stand-in reference shapes are generic. So the point
   estimate keeps the data-driven common shape and the scenarios only size the margin.
3. Scenarios: k = 0 (network shape for all: the estimate we use), k = 1 (mix-adjusted),
   k = 2 (contrast between groups doubled). The spread between the
   scenarios is the allocation margin of each GR and hour: how much its value moves
   if the reference shapes are wrong by about as much as they differ from the average.

The allocation margin is not calibrated (no GR is metered). On synthetic data the scenario
spread was too wide for GRs of homes and too narrow at the peak hours of GRs with many shops.
So: GRs of mostly homes get a flat margin (config.FLAT_ALLOC_MARGIN), since the common shape
fits them; GRs with many businesses keep the scenario spread and are flagged low reliability.
"""
import numpy as np
import pandas as pd

from . import tisg
from .timeutil import day_type


def group_of(code):
    cat, _z, cls = tisg.parse(code)
    return "COM" if cat.startswith("T") or cls in ("2", "3") else "RES"


GROUPS = ("RES", "COM")


def _bump(h, centre, width):
    d = np.minimum(np.abs(h - centre), 24 - np.abs(h - centre))
    return np.exp(-0.5 * (d / width) ** 2)


_h = np.arange(24)  # hour of gas day, 0 = 06:00 local
# STAND-IN reference shapes (smooth generic curves). Replace with BDEW hourly factors or,
# better, with hourly data for a sample of Areti customers per group.
REF = {
    ("RES", 0): 0.35 + 1.0 * _bump(_h, 1.5, 1.5) + 0.9 * _bump(_h, 13.5, 2.0),   # weekday: 07-08 and 19-20 peaks
    ("RES", 1): 0.35 + 0.9 * _bump(_h, 3.0, 2.0) + 0.9 * _bump(_h, 13.5, 2.0),   # weekend: later morning
    ("COM", 0): 0.15 + 1.0 * ((_h >= 2) & (_h <= 12)) * 1.0 + 0.3 * _bump(_h, 1.5, 1.0),  # 08-19 open
    ("COM", 1): 0.15 + 0.35 * ((_h >= 3) & (_h <= 10)),
}
REF = {k: v / v.sum() for k, v in REF.items()}


def weekend_flag(days):
    return (day_type(days) > 0).astype(int)


def group_daily(inp, daily, profiled_by_group):
    """Daily volume per node and group: metered readings by group + profiled volume by group.
    Daily-metered MP customers fall entirely in the group of their own profile code."""
    cust = inp["customers"].copy()
    cust["grp"] = cust["profile_code"].map(group_of)
    rd = inp["daily_readings"].merge(cust[["pdr_id", "gr_id", "grp"]], on="pdr_id")
    met = rd.groupby(["gas_day", "gr_id", "grp"])["volume_sm3"].sum().unstack([1, 2])
    out = met.add(profiled_by_group.reindex(columns=met.columns.union(profiled_by_group.columns)), fill_value=0)
    out = out.reindex(daily.index).fillna(0)
    nodes = inp["nodes"].set_index("node_id")
    for n in daily.columns:
        if n not in out.columns.get_level_values(0):
            g = group_of(nodes.loc[n, "profile_code"]) if "profile_code" in nodes and pd.notna(nodes.loc[n].get("profile_code")) else "COM"
            out[(n, g)] = daily[n]
    return out.sort_index(axis=1)


def mix_ratio(shares_by_group, weekend):
    """shares_by_group: dict node -> {group: share of daily volume}. Returns node -> 24-vector of
    (mix shape of the node / mix shape of all nodes together)."""
    ref = {g: REF[(g, weekend)] for g in GROUPS}
    mix = {n: sum(s.get(g, 0) * ref[g] for g in GROUPS) for n, s in shares_by_group.items()}
    return mix


def apply(common_share, hod, node_mix, net_mix, k):
    """Redistribute a day's common hourly share for one node. Arrays over the day's timestamps."""
    r = (node_mix[hod] / net_mix[hod]) ** k
    s = common_share * r
    return s / s.sum()


SCENARIOS = (1, 2)   # k values compared with the common shape (k = 0)


def recent_mix(gdaily, issue, target, nodes, window=14):
    """Group shares per node from the `window` days before the issue with the same weekend flag
    as the target day (data known at issue time). Returns (node mixes, network mix) for the target."""
    days = gdaily.index
    wk_t = int(weekend_flag([target])[0])
    past = days[(days < issue) & (days >= issue - pd.Timedelta(days=4 * window))]
    past = past[weekend_flag(past) == wk_t][-window:]
    g = gdaily.loc[past].sum()
    ref = {k: REF[(k, wk_t)] for k in GROUPS}
    mix, tot = {}, {k: 0.0 for k in GROUPS}
    for n in nodes:
        v = {k: float(g.get((n, k), 0.0)) for k in GROUPS}
        s = sum(v.values()) or 1.0
        mix[n] = sum(v[k] / s * ref[k] for k in GROUPS)
        for k in GROUPS:
            tot[k] += v[k]
    T = sum(tot.values()) or 1.0
    return mix, sum(tot[k] / T * ref[k] for k in GROUPS)


def allocation_margin(f, gdaily, daily_nodes, hod_of):
    """Relative up / down allocation margin per forecast row of a daily-volume node, and a
    reliability flag.

    - Mostly homes (business share <= LOW_RELIABILITY_COM_SHARE): the common shape fits, so a
      flat margin of FLAT_ALLOC_MARGIN at every hour. reliability = "normal".
    - Mostly businesses, or a single daily-metered customer: the common shape misses their
      hours, so the hourly spread of the mix scenarios is used (best available, still too
      narrow at peaks on synthetic data). reliability = "low".
    """
    from .config import FLAT_ALLOC_MARGIN, LOW_RELIABILITY_COM_SHARE
    f = f.copy()
    f["alloc_up"], f["alloc_dn"] = 0.0, 0.0
    f["com_share"], f["reliability"] = np.nan, "normal"
    sel = f["node"].isin(daily_nodes)
    hod = hod_of(f["timestamp_utc"])
    for (issue, target), g in f[sel].groupby(["issue", "target"]):
        mix, net = recent_mix(gdaily, issue, target, daily_nodes)
        days = gdaily.index
        past = gdaily.loc[days[(days < issue)][-28:]].sum()
        for n, gn in g.groupby("node"):
            idx = gn.index.values
            v = {k: float(past.get((n, k), 0.0)) for k in GROUPS}
            com = v["COM"] / (sum(v.values()) or 1.0)
            f.loc[idx, "com_share"] = com
            if com <= LOW_RELIABILITY_COM_SHARE:
                f.loc[idx, "alloc_up"] = FLAT_ALLOC_MARGIN
                f.loc[idx, "alloc_dn"] = FLAT_ALLOC_MARGIN
                continue
            f.loc[idx, "reliability"] = "low"
            p = gn["p50"].values
            tot = p.sum()
            if tot <= 0:
                continue
            base = p / tot
            h = hod[f.index.get_indexer(idx)]
            dev = np.stack([apply(base, h, mix[n], net, k) / base - 1 for k in SCENARIOS])
            f.loc[idx, "alloc_up"] = np.clip(dev.max(0), 0, None)
            f.loc[idx, "alloc_dn"] = np.clip(-dev.min(0), 0, None)
    return f


def combine(f):
    """Final P10 / P90: forecast margin and allocation margin combined as independent errors
    (root sum of squares of the relative margins). Keeps the forecast-only band as p10_fc / p90_fc."""
    f = f.copy()
    f["p10_fc"], f["p90_fc"] = f["p10"], f["p90"]
    up_fc = (f["p90"] / f["p50"] - 1).clip(lower=0).fillna(0)
    dn_fc = (1 - f["p10"] / f["p50"]).clip(lower=0).fillna(0)
    f["p90"] = f["p50"] * (1 + np.sqrt(up_fc ** 2 + f["alloc_up"] ** 2))
    f["p10"] = (f["p50"] * (1 - np.sqrt(dn_fc ** 2 + f["alloc_dn"] ** 2))).clip(lower=0)
    return f
