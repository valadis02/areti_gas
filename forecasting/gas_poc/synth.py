"""Synthetic Areti-like data for a small radial MP network.

Writes the files we expect Areti to deliver (data/) and the hidden truth (data_truth/),
which only exists here and lets us check the estimates per GR.

Network: 1 Re.Mi., 6 GRs, 3 large MP customers (2 hourly-metered, 1 daily-metered).
"""
import numpy as np
import pandas as pd

from . import config as C
from .timeutil import day_type, gas_day, hour_of_gas_day, hourly_index

RNG = np.random.default_rng(C.SEED)

# ---- consumption categories -------------------------------------------------
# daily volume per customer [Sm3/day] = base + heat * HDD, times a day-type factor
CATEGORIES = {
    #          base  heat  dayfac(weekday, sat, sun/hol)  profile code
    "RES_H": (0.55, 0.36, (1.00, 1.05, 1.08), "C3D1"),   # residential, heating + DHW
    "RES_C": (0.40, 0.02, (1.00, 1.10, 1.15), "C2X1"),   # residential, cooking/DHW only
    "COM":   (2.20, 1.10, (1.00, 0.55, 0.25), "T2D3"),   # shops / offices, heating
}

# 24 values over the gas day (h0 = 06:00 local); normalised later
_SHAPE_RES_WD = np.array([5, 9, 8, 6, 4.5, 4, 4, 4, 4.5, 4.5, 4.5, 5, 6, 7.5, 8, 7.5, 6.5, 5, 3, 1.5, 1, 1, 1, 2.5])
_SHAPE_RES_WE = np.array([2.5, 4, 6.5, 8, 7, 6, 5.5, 5, 5, 5, 5, 5.5, 6.5, 7.5, 8, 7.5, 6.5, 5, 3, 1.5, 1, 1, 1, 1.5])
_SHAPE_RESC = np.array([3, 7, 5, 3, 3, 4, 8, 7, 4, 3, 3, 4, 7, 9, 8, 5, 3, 2, 1, 0.5, 0.5, 0.5, 0.5, 1])
_SHAPE_COM_WD = np.array([2, 7, 9, 9, 8, 7, 7, 7, 7, 7, 7, 6.5, 5, 3, 1.5, 1, 1, 1, 1, 1, 1, 1, 1, 1.5])
_SHAPE_COM_WE = np.array([1.5, 3, 5, 6, 6, 6, 6, 5.5, 5, 4.5, 4, 3.5, 3, 2, 1.5, 1, 1, 1, 1, 1, 1, 1, 1, 1])


def category_shape(cat, dtype, t_mean):
    """Hourly share over the gas day for one category, day type and daily mean temperature."""
    if cat == "RES_H":
        s = _SHAPE_RES_WD if dtype == 0 else _SHAPE_RES_WE
        s = s / s.sum()
        flat = np.full(24, 1 / 24)
        w = np.clip((10 - t_mean) / 15, 0, 0.45)  # cold days: heating runs longer, flatter curve
        s = (1 - w) * s + w * flat
    elif cat == "RES_C":
        s = _SHAPE_RESC
    else:
        s = _SHAPE_COM_WD if dtype == 0 else _SHAPE_COM_WE
    return s / s.sum()


GRS = {  # gr_id: (n_customers, mix RES_H/RES_C/COM)
    "GR-01": (520, (0.85, 0.12, 0.03)),
    "GR-02": (380, (0.60, 0.15, 0.25)),
    "GR-03": (450, (0.80, 0.15, 0.05)),
    "GR-04": (260, (0.45, 0.10, 0.45)),   # centre, many shops
    "GR-05": (600, (0.88, 0.10, 0.02)),
    "GR-06": (180, (0.70, 0.25, 0.05)),
}
DAILY_METERED_SHARE = 0.70   # rest: annual consumption + profile code only


def temperature(idx):
    """Pescara-like hourly temperature: seasonal + persistent daily anomaly + diurnal cycle."""
    local = idx.tz_convert(C.TZ)
    doy = local.dayofyear.values
    seasonal = 15.6 - 8.6 * np.cos(2 * np.pi * (doy - 20) / 365.25)
    days = pd.DatetimeIndex(local.normalize().tz_localize(None))
    ud = days.unique()
    an = np.zeros(len(ud))
    for i in range(1, len(ud)):
        an[i] = 0.8 * an[i - 1] + RNG.normal(0, 1.6)
    # a few cold spells in each winter
    for y in (2024, 2025, 2026):
        for start in RNG.choice(pd.date_range(f"{y}-01-01", f"{y}-02-20"), 2, replace=False):
            m = (ud >= start) & (ud < start + pd.Timedelta(days=int(RNG.integers(3, 7))))
            an[m] -= RNG.uniform(4, 7)
    anomaly = pd.Series(an, index=ud).reindex(days).values
    diurnal = 3.5 * np.cos(2 * np.pi * (local.hour.values - 15) / 24)
    return seasonal + anomaly + diurnal + RNG.normal(0, 0.4, len(idx))


def generate():
    C.DATA.mkdir(parents=True, exist_ok=True)
    C.TRUTH.mkdir(parents=True, exist_ok=True)

    idx = hourly_index(C.START_UTC, C.END_UTC)
    temp = pd.DataFrame({"timestamp_utc": idx, "temp_c": temperature(idx).round(2)})
    temp.to_csv(C.DATA / "temperature_hourly.csv", index=False)

    from .timeutil import daily_temperature
    dtemp = daily_temperature(temp)
    days = dtemp.index
    dtypes = day_type(days)
    hdd_d = dtemp["hdd"].values

    # ---- customers -----------------------------------------------------
    rows = []
    for gr, (n, mix) in GRS.items():
        cats = RNG.choice(list(CATEGORIES), size=n, p=mix)
        for k, cat in enumerate(cats):
            rows.append(dict(pdr_id=f"PDR-{gr[-2:]}{k:04d}", gr_id=gr, category=cat,
                             profile_code=CATEGORIES[cat][3],
                             size=RNG.lognormal(0, 0.45),
                             heat_resp=RNG.lognormal(0, 0.2),
                             daily_metered=RNG.random() < DAILY_METERED_SHARE))
    cust = pd.DataFrame(rows)

    # daily volume per customer and gas day
    base = cust["category"].map({k: v[0] for k, v in CATEGORIES.items()}).values
    heat = cust["category"].map({k: v[1] for k, v in CATEGORIES.items()}).values
    dayfac = np.stack([np.array(CATEGORIES[c][2])[dtypes] for c in cust["category"]])
    vol = (cust["size"].values[:, None]
           * (base[:, None] + heat[:, None] * cust["heat_resp"].values[:, None] * hdd_d[None, :])
           * dayfac * RNG.lognormal(0, 0.12, (len(cust), len(days))))

    # annual consumption over the first gas year (as in the register), with 4 % error
    first_year = days < pd.Timestamp("2024-10-01")
    cust["annual_consumption_sm3"] = (vol[:, first_year].sum(1) * RNG.normal(1, 0.04, len(cust))).round(0)

    reg = cust[["pdr_id", "gr_id", "category", "profile_code", "annual_consumption_sm3", "daily_metered"]]
    reg.to_csv(C.DATA / "customers.csv", index=False)

    m = cust["daily_metered"].values
    rd = pd.DataFrame(vol[m] * RNG.normal(1, 0.01, (m.sum(), len(days))), index=cust.loc[m, "pdr_id"], columns=days)
    rd = rd.stack().rename("volume_sm3").reset_index().rename(columns={"level_1": "gas_day"})
    rd["volume_sm3"] = rd["volume_sm3"].round(3)
    rd.to_csv(C.DATA / "daily_readings.csv", index=False)

    # ---- true hourly consumption per GR (category volume x category shape) --------
    hod = hour_of_gas_day(idx)
    gd = gas_day(idx)
    day_pos = pd.Index(days).get_indexer(gd)
    truth = {}
    for gr in GRS:
        sel = (cust["gr_id"] == gr).values
        series = np.zeros(len(idx))
        for cat in CATEGORIES:
            cs = sel & (cust["category"] == cat).values
            if not cs.any():
                continue
            dv = vol[cs].sum(0)  # daily volume of this category behind the GR
            shapes = np.stack([category_shape(cat, dtypes[j], dtemp["t_mean"].iloc[j]) for j in range(len(days))])
            # 23/25-hour gas days at DST change: renormalise over the hours that exist
            sh = shapes[day_pos, hod]
            norm = pd.Series(sh).groupby(day_pos).transform("sum").values
            series += dv[day_pos] * sh / norm
        truth[gr] = series * RNG.lognormal(0, 0.03, len(idx))

    # ---- large MP customers -------------------------------------------------------
    t_h = temp["temp_c"].values
    dtype_h = dtypes[day_pos]
    local_h = idx.tz_convert(C.TZ).hour.values
    shift = (local_h >= 6) & (local_h < 22) & (dtype_h == 0)
    mp01 = np.where(shift, 260, 70) + 4.0 * np.maximum(0, 16 - t_h) + RNG.normal(0, 12, len(idx))
    stop = np.isin(day_pos, RNG.choice(len(days), 25, replace=False))  # maintenance days
    mp02 = np.where(stop, 15, 140 + RNG.normal(0, 6, len(idx))) + 1.5 * np.maximum(0, 15 - t_h)
    mp03 = 22 + 2.2 * np.maximum(0, 18 - t_h) + np.where((local_h >= 7) & (local_h < 20), 9, 0) + RNG.normal(0, 2, len(idx))
    truth["MP-01"], truth["MP-02"], truth["MP-03"] = [np.maximum(x, 0) for x in (mp01, mp02, mp03)]

    truth_df = pd.DataFrame(truth)
    truth_df.insert(0, "timestamp_utc", idx)

    # nodes table
    nodes = pd.DataFrame(
        [(g, "GR", "daily", None, None) for g in GRS]
        + [("MP-01", "MP", "hourly", "industrial", "T1D3"), ("MP-02", "MP", "hourly", "industrial", "T1D1"),
           ("MP-03", "MP", "daily", "hospital", "T2D1")],
        columns=["node_id", "node_type", "metering", "note", "profile_code"])
    nodes.to_csv(C.DATA / "nodes.csv", index=False)

    hourly_mp = truth_df[["timestamp_utc", "MP-01", "MP-02"]].melt("timestamp_utc", var_name="node_id", value_name="flow_sm3h")
    hourly_mp["flow_sm3h"] = (hourly_mp["flow_sm3h"] * RNG.normal(1, 0.005, len(hourly_mp))).round(2)
    hourly_mp.to_csv(C.DATA / "mp_hourly.csv", index=False)

    mp03_daily = truth_df.groupby(gd)["MP-03"].sum().rename("volume_sm3").reset_index()
    mp03_daily.insert(0, "node_id", "MP-03")
    mp03_daily = mp03_daily.rename(columns={"index": "gas_day", "timestamp_utc": "gas_day"})
    mp03_daily.columns = ["node_id", "gas_day", "volume_sm3"]
    mp03_daily.to_csv(C.DATA / "mp_daily.csv", index=False)

    # ---- Re.Mi. inflow = consumption + background leakage, metered with small error ----
    consumption = truth_df.drop(columns="timestamp_utc").sum(1).values
    leak = 0.018 * consumption.mean() * RNG.normal(1, 0.05, len(idx))  # constant set-point -> ~constant leak
    remi = (consumption + leak) * RNG.normal(1, 0.003, len(idx))
    pd.DataFrame({"timestamp_utc": idx, "flow_sm3h": remi.round(2)}).to_csv(C.DATA / "remi_hourly.csv", index=False)

    truth_df["leakage"] = leak
    truth_df.to_csv(C.TRUTH / "consumption_hourly_true.csv", index=False)
    return truth_df


if __name__ == "__main__":
    t = generate()
    print(t.drop(columns="timestamp_utc").describe().T[["mean", "max"]].round(1))
