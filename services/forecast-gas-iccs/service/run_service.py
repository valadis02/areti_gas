"""ICCS gas demand forecasting service for OpenEnergyTwin.

Replays past gas days, as the PoC does: for each issue day it publishes one 48 h forecast
envelope per node (P10/P50/P90, Sm3/h) to the forecast topic.

Data source. OET's measurement-timescaledb stores each record with the Kafka arrival time,
not the measurement time, so historical series cannot be loaded through it yet. Until FIT
provides a historical store, the service reads the Areti-like files from DATA_DIR (same
layout as forecasting/data/). Forecasts are computed once at start-up (~1-2 min), or read
from FORECASTS_CSV if given.

Environment:
    KAFKA_BROKER             default kafka-1:9092
    KAFKA_SECURITY_PROTOCOL  PLAINTEXT (default) or SSL (+ SSL_CA_FILE, SSL_CERT_FILE, SSL_KEY_FILE, SSL_PASSWORD)
    FORECAST_TOPIC           default Forecast.ICCS.GasDemand
    MIRROR_TOPIC             optional, e.g. Forecast.Proloaf.Load: the only forecast topic that
                             measurement-timescaledb persists today
    DATA_DIR                 default /data
    FORECASTS_CSV            optional: skip the pipeline and publish this file (forecasts_48h.csv format)
    REPLAY_START, REPLAY_END first and last issue day to publish (YYYY-MM-DD); default: the last 7 days
    PUBLISH_INTERVAL_S       pause between forecast runs, default 5 (one run = one gas day)
    LOOP                     1 = restart the replay at the end (demo), default 0

CLI:
    --dry-run                compute, print the first envelope and a summary, publish nothing
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve()
_SVC = HERE.parents[1]                 # services/forecast-gas-iccs (repo) or /app (container)
sys.path.insert(0, str(_SVC))          # service package
for _cand in (_SVC.parent.parent / "forecasting", _SVC / "forecasting"):  # repo / container layout
    if _cand.is_dir():
        sys.path.insert(0, str(_cand))

from service.envelope import envelopes_for_issue, serialise  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("forecast-gas-iccs")


def load_forecasts() -> tuple[pd.DataFrame, dict]:
    data_dir = Path(os.environ.get("DATA_DIR", "/data"))
    nodes = pd.read_csv(data_dir / "nodes.csv")
    node_types = dict(zip(nodes["node_id"], nodes["node_type"]))
    csv = os.environ.get("FORECASTS_CSV")
    if csv:
        r = pd.read_csv(csv)
        f = pd.DataFrame({
            "issue": pd.to_datetime(r["issue_time"].str[:10]),
            "lead": r["lead_day"], "target": pd.to_datetime(r["gas_day"]),
            "timestamp_utc": pd.to_datetime(r["timestamp_utc"], utc=True),
            "node": r["node_id"], "p10": r["p10"], "p50": r["p50"], "p90": r["p90"],
            "reliability": r["reliability"] if "reliability" in r else "normal"})
        log.info("loaded %d forecast rows from %s", len(f), csv)
        return f, node_types
    from gas_poc import pipeline
    res = pipeline.build(data_dir=data_dir, log=log.info)
    return res["forecasts"], node_types


def issues_to_publish(f: pd.DataFrame) -> list[pd.Timestamp]:
    issues = sorted(f["issue"].unique())
    start, end = os.environ.get("REPLAY_START"), os.environ.get("REPLAY_END")
    if start or end:
        lo = pd.Timestamp(start) if start else issues[0]
        hi = pd.Timestamp(end) if end else issues[-1]
        return [i for i in issues if lo <= i <= hi]
    return issues[-7:]


async def publish(f, node_types, issues) -> None:
    from aiokafka import AIOKafkaProducer
    from service.kafka_io import producer_kwargs

    topic = os.environ.get("FORECAST_TOPIC", "Forecast.ICCS.GasDemand")
    mirror = os.environ.get("MIRROR_TOPIC")
    interval = float(os.environ.get("PUBLISH_INTERVAL_S", "5"))
    loop = os.environ.get("LOOP", "0") == "1"
    bootstrap = os.environ.get("KAFKA_BROKER", "kafka-1:9092")

    producer = AIOKafkaProducer(**producer_kwargs(bootstrap))
    await producer.start()
    log.info("connected to %s, publishing %d runs to %s%s", bootstrap, len(issues), topic,
             f" (+ mirror {mirror})" if mirror else "")
    try:
        while True:
            for i in issues:
                envs = envelopes_for_issue(f[f["issue"] == i], node_types)
                for e in envs:
                    wire = serialise(e)
                    await producer.send_and_wait(topic, wire, key=e["series_id"].encode())
                    if mirror:
                        await producer.send_and_wait(mirror, wire, key=e["series_id"].encode())
                log.info("run %s: %d node forecasts, %d steps each", pd.Timestamp(i).date(), len(envs),
                         envs[0]["horizon_steps"] if envs else 0)
                await asyncio.sleep(interval)
            if not loop:
                break
    finally:
        await producer.stop()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    f, node_types = load_forecasts()
    issues = issues_to_publish(f)
    if not issues:
        log.error("no forecast runs in the requested window")
        return 1
    if a.dry_run:
        envs = envelopes_for_issue(f[f["issue"] == issues[0]], node_types)
        e = dict(envs[0])
        e["values"], e["timestamps"], e["lead_days"] = e["values"][:3] + ["..."], e["timestamps"][:3] + ["..."], e["lead_days"][:3] + ["..."]
        import json
        print(json.dumps(e, indent=1))
        log.info("dry run: %d runs from %s to %s, %d nodes each; nothing published",
                 len(issues), pd.Timestamp(issues[0]).date(), pd.Timestamp(issues[-1]).date(), len(envs))
        return 0
    asyncio.run(publish(f, node_types, issues))
    return 0


if __name__ == "__main__":
    sys.exit(main())
