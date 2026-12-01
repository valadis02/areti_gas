"""ICCS gas demand forecast -> OET forecast envelope.

Same shape as the ProLoaf envelope in external-adapters
(`proloaf_measurement_producer.MeasurementEnvelope`: horizon x quantiles), so whatever
consumes `Forecast.Proloaf.Load` can read it. Differences, all additive:

- `values` (not `values_mw`) with an explicit `unit` = "Sm3/h"
- `timestamps`: start of every step, ISO 8601 with UTC offset. Gas days at the DST
  change have 23 or 25 hours, so step index alone is not enough.
- `node_type`, `gas_day_start_hour`, `lead_days` for the gas conventions.
- `reliability`: "low" for nodes whose hourly shape is not trusted (many business
  customers, or one daily-metered customer); their P10/P90 is indicative only.

One envelope per node and forecast run. `series_id` is the node id; once FIT's gas data
model exists it becomes the asset mRID.
"""
from __future__ import annotations

import json
import uuid

import pandas as pd

SCHEMA_VERSION = "iccs-gas-forecast/v0.1"
QUANTILES = [0.1, 0.5, 0.9]
TZ = "Europe/Rome"


def _iso(ts) -> list[str]:
    s = pd.DatetimeIndex(ts).tz_convert(TZ).strftime("%Y-%m-%dT%H:%M:%S%z")
    return list(s.str.replace(r"(\d\d)(\d\d)$", r"\1:\2", regex=True))


def envelopes_for_issue(f_issue: pd.DataFrame, node_types: dict[str, str], gas_day_start_hour: int = 6) -> list[dict]:
    """f_issue: forecast rows of one issue (columns issue, lead, target, timestamp_utc, node, p10, p50, p90)."""
    issue_day = pd.Timestamp(f_issue["issue"].iloc[0])
    origin = (issue_day + pd.Timedelta(hours=gas_day_start_hour)).tz_localize(TZ)
    out = []
    for node, g in f_issue.sort_values("timestamp_utc").groupby("node"):
        out.append({
            "@id": f"_{uuid.uuid4()}",
            "series_id": node,
            "node_type": node_types.get(node, "unknown"),
            "reliability": str(g["reliability"].iloc[0]) if "reliability" in g else "normal",
            "kind": "gas-demand-forecast",
            "quantity": "consumption",
            "unit": "Sm3/h",
            "horizon_steps": len(g),
            "step_seconds": 3600,
            "quantiles": QUANTILES,
            "values": g[["p10", "p50", "p90"]].round(3).values.tolist(),
            "timestamps": _iso(g["timestamp_utc"]),
            "lead_days": g["lead"].astype(int).tolist(),
            "forecast_origin_iso": origin.isoformat(),
            "gas_day_start_hour": gas_day_start_hour,
            "producer": "ICCS",
            "schema_version": SCHEMA_VERSION,
        })
    return out


def serialise(envelope: dict) -> bytes:
    return json.dumps(envelope).encode("utf-8")
