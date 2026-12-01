"""End-to-end run: inputs -> past-hour estimates -> 48 h forecasts -> outputs + evaluation.

    python run.py --synthetic      # regenerate the synthetic Areti-like data first
    python run.py                  # use whatever is in data/ (real data: same file layout)
"""
import argparse
import time

import numpy as np
import pandas as pd

from gas_poc import config as C
from gas_poc import pipeline
from gas_poc.evaluate import benchmark_profile, benchmark_week, interval_table, point_table
from gas_poc.output import estimate_records, forecast_json, forecast_records


def md(df, fmt="{:.3f}"):
    df = df.copy()
    for c in df.columns:
        if df[c].dtype.kind == "f":
            df[c] = df[c].map(lambda v: fmt.format(v) if np.isfinite(v) else "")
    return df.to_markdown(index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    if a.synthetic:
        from gas_poc import synth
        synth.generate()
    C.OUT.mkdir(exist_ok=True)

    r = pipeline.build()
    inp, est, daily, shape, share_profiled, f = (r[k] for k in ("inp", "est", "daily", "shape", "share_profiled", "forecasts"))
    daily_nodes = list(daily.columns)
    hourly_nodes = [c for c in est.columns if c not in daily_nodes]
    print(f"pipeline done ({time.time()-t0:.0f}s)")

    test = f[f["issue"] >= C.TEST_START].copy()
    test["bm_week"] = benchmark_week(test, est)
    test["bm_profile"] = benchmark_profile(test, inp, est, shape, daily_nodes)

    # ---- outputs in the proposed exchange format ----
    rec = forecast_records(test, inp["nodes"])
    rec.to_csv(C.OUT / "forecasts_48h.csv", index=False)
    estimate_records(est, inp["nodes"], hourly_nodes).to_csv(C.OUT / "past_hour_estimates.csv", index=False)
    cold_issue = test.loc[test["band"] == 0, "issue"].min()
    issue_str = rec.loc[test["issue"].values == cold_issue, "issue_time"].iloc[0]
    (C.OUT / "forecast_example.json").write_text(forecast_json(rec, issue_str))

    # ---- evaluation ----
    truth = None
    tp = C.TRUTH / "consumption_hourly_true.csv"
    if tp.exists():
        truth = pd.read_csv(tp, parse_dates=["timestamp_utc"]).set_index("timestamp_utc")
        truth.index = truth.index.tz_convert("UTC") if truth.index.tz else truth.index.tz_localize("UTC")

    pt = point_table(test, est, truth, ["p50", "bm_profile", "bm_week"])
    ref = truth[est.columns] if truth is not None else est
    it = interval_table(test, ref, ["_fc", ""])
    it_gr = interval_table(test[test["node"].str.startswith("GR")], ref, ["_fc", ""])

    # where the margin is calibrated: network level of the daily-volume nodes, and hourly MP customers
    rows = []
    for tag in ("_fc", ""):
        g = test[test["node"].isin(daily_nodes)].groupby(["issue", "lead", "timestamp_utc", "band"], as_index=False)[
            [f"p10{tag}", "p50", f"p90{tag}"]].sum()
        g["act"] = est[daily_nodes].sum(axis=1).reindex(g["timestamp_utc"]).values
        for name, sel in [("all hours", g.index == g.index), ("cold days (<8C)", g["band"] == 0)]:
            x = g[sel]
            rows.append({"margin": {"_fc": "forecast only (before)", "": "+ allocation (after)"}[tag], "level": "network (GRs + MP-03) vs estimate", "subset": name,
                         "P90 exceeded (target 10%)": (x["act"] > x[f"p90{tag}"]).mean(),
                         "P10-P90 coverage (target 80%)": ((x["act"] >= x[f"p10{tag}"]) & (x["act"] <= x[f"p90{tag}"])).mean()})
        for n in hourly_nodes:
            x = test[test["node"] == n]
            a = est[n].reindex(x["timestamp_utc"]).values
            rows.append({"margin": {"_fc": "forecast only (before)", "": "+ allocation (after)"}[tag], "level": n, "subset": "all hours",
                         "P90 exceeded (target 10%)": (a > x[f"p90{tag}"].values).mean(),
                         "P10-P90 coverage (target 80%)": ((a >= x[f"p10{tag}"].values) & (a <= x[f"p90{tag}"].values)).mean()})
    it_cal = pd.DataFrame(rows)

    # estimates vs truth (synthetic only)
    lines = ["# Results (synthetic data)", "",
             f"Test year: issues from {C.TEST_START}, 48 h horizon (lead_day 1 = gas day i, 2 = gas day i+1). "
             "Replay with measured temperatures.", ""]
    if truth is not None:
        remi = inp["remi"].set_index("timestamp_utc")["flow_sm3h"]
        rows = []
        for n in est.columns:
            e, t = est[n], truth[n].reindex(est.index)
            rows.append({"node": n, "hourly nMAE": (e - t).abs().mean() / t.mean(),
                         "daily bias": (e.sum() - t.sum()) / t.sum(),
                         "share of volume on standard profiles": share_profiled.get(n, 0.0)})
        lines += ["## Steps 1-2: past-hour estimates vs truth", "", md(pd.DataFrame(rows)), "",
                  f"Re.Mi. inflow minus estimated consumption (mean): {(remi - est.sum(axis=1)).mean():.2f} Sm3/h; "
                  f"true leakage: {truth['leakage'].mean():.2f} Sm3/h.", ""]
    lines += ["## Step 3: point accuracy, nMAE (lower is better)", "",
              "`vs est`: against the past-hour estimates (possible with real data). "
              "`vs true`: against the hidden truth (synthetic only).", "", md(pt), "",
              "## P10-P90 where the forecast margin is calibrated", "", md(it_cal), "",
              "## P10-P90 before and after the allocation margin: all nodes (vs truth)", "", md(it), "",
              "## P10-P90 before and after the allocation margin: GRs only (vs truth)", "", md(it_gr), ""]
    (C.OUT / "results.md").write_text("\n".join(lines))
    print("\n".join(lines))
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
