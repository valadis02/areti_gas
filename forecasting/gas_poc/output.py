"""Exchange format proposed to INESC TEC (to be agreed).

One row per node and hour. Timestamps are the START of the hour in ISO 8601 with the local
UTC offset (Europe/Rome), plus the UTC time, so DST days (23 / 25 hours) are unambiguous.
"""
import json

import pandas as pd

from . import config as C

FORECAST_COLUMNS = ["issue_time", "node_id", "node_type", "gas_day", "lead_day",
                    "timestamp_local", "timestamp_utc", "p10", "p50", "p90", "unit", "quantity", "reliability"]
ESTIMATE_COLUMNS = ["node_id", "node_type", "gas_day", "timestamp_local", "timestamp_utc",
                    "value", "unit", "quantity", "source"]


def _iso_local(ts):
    return pd.DatetimeIndex(ts).tz_convert(C.TZ).strftime("%Y-%m-%dT%H:%M:%S%z").str.replace(r"(\d\d)(\d\d)$", r"\1:\2", regex=True)


def _iso_utc(ts):
    return pd.DatetimeIndex(ts).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def forecast_records(f, nodes):
    ntype = nodes.set_index("node_id")["node_type"]
    issue_utc = (f["issue"].dt.tz_localize(None) + pd.Timedelta(hours=C.GAS_DAY_START_HOUR)).dt.tz_localize(C.TZ)
    out = pd.DataFrame({
        "issue_time": _iso_local(issue_utc),
        "node_id": f["node"].values,
        "node_type": ntype.reindex(f["node"]).values,
        "gas_day": f["target"].dt.strftime("%Y-%m-%d").values,
        "lead_day": f["lead"].values,
        "timestamp_local": _iso_local(f["timestamp_utc"]),
        "timestamp_utc": _iso_utc(f["timestamp_utc"]),
        "p10": f["p10"].round(2).values, "p50": f["p50"].round(2).values, "p90": f["p90"].round(2).values,
        "unit": "Sm3/h", "quantity": "consumption_forecast",
        "reliability": f["reliability"].values if "reliability" in f else "normal",
    })
    return out[FORECAST_COLUMNS]


def estimate_records(est, nodes, metered_hourly):
    long = est.stack().rename("value").reset_index()
    long.columns = ["timestamp_utc", "node_id", "value"]
    ntype = nodes.set_index("node_id")["node_type"]
    from .timeutil import gas_day
    return pd.DataFrame({
        "node_id": long["node_id"], "node_type": ntype.reindex(long["node_id"]).values,
        "gas_day": gas_day(long["timestamp_utc"]).strftime("%Y-%m-%d"),
        "timestamp_local": _iso_local(long["timestamp_utc"]),
        "timestamp_utc": _iso_utc(long["timestamp_utc"]),
        "value": long["value"].round(2), "unit": "Sm3/h", "quantity": "consumption_estimate",
        "source": ["measured" if n in metered_hourly else "estimated" for n in long["node_id"]],
    })[ESTIMATE_COLUMNS]


def forecast_json(records, issue_time):
    """One forecast run as a message, e.g. for a broker topic."""
    r = records[records["issue_time"] == issue_time]
    msg = {"issue_time": issue_time, "unit": "Sm3/h", "quantity": "consumption_forecast",
           "horizon_hours": int(r["timestamp_utc"].nunique()), "quantiles": [0.1, 0.5, 0.9], "nodes": []}
    for n, g in r.groupby("node_id"):
        msg["nodes"].append({"node_id": n, "node_type": g["node_type"].iloc[0],
                             "reliability": g["reliability"].iloc[0] if "reliability" in g else "normal",
                             "values": g[["timestamp_local", "p10", "p50", "p90"]].to_dict("records")})
    return json.dumps(msg, indent=1)
