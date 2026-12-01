"""Step 3: 48-hour forecast (gas day i and i+1), replayed over history.

Issued at 06:00 local of gas day i with data up to the end of gas day i-1.
In the replay, measured temperatures stand in for weather forecasts (as in the concept).

- Daily-volume nodes (GRs, daily-metered MP customers): LightGBM on the daily volume,
  times an hourly-shape LightGBM (one shape for all GRs, as in the concept's first approach).
- Hourly-metered MP customers: one LightGBM per customer on the hourly series.
- P10 / P90: P50 + margin calibrated on recent errors (see margins.py).
"""
import lightgbm as lgb
import numpy as np
import pandas as pd

from . import config as C
from .timeutil import daily_temperature, day_type, gas_day, hour_of_gas_day

LGB = dict(n_estimators=300, learning_rate=0.05, num_leaves=15, min_child_samples=20,
           subsample=0.9, subsample_freq=1, colsample_bytree=0.9, verbose=-1, random_state=C.SEED)


def _doy(days):
    d = pd.DatetimeIndex(days).dayofyear.values
    return np.sin(2 * np.pi * d / 365.25), np.cos(2 * np.pi * d / 365.25)


class Forecaster:
    def __init__(self, inp, est, daily, shape):
        self.inp = inp
        self.dtemp = daily_temperature(inp["temp"])
        self.days = self.dtemp.index
        self.daily = daily.reindex(self.days)               # observed daily volumes (step 1)
        self.daily_nodes = list(daily.columns)
        self.hourly_nodes = [c for c in est.columns if c not in self.daily_nodes]
        self.scale = self.daily.iloc[:365].mean()          # fixed per-node scale, first year
        self.dtype = pd.Series(day_type(self.days), index=self.days)

        self.ts = est.index
        self.ts_day = gas_day(self.ts)
        self.ts_hod = hour_of_gas_day(self.ts)
        self.temp_h = inp["temp"].set_index("timestamp_utc")["temp_c"].reindex(self.ts).values
        self.shape = shape.set_index("timestamp_utc")["share"].reindex(self.ts).values
        self.est = est

        # day x hour grids for the hourly-metered customers (lags)
        self.grid = {n: pd.DataFrame({"d": self.ts_day, "h": self.ts_hod, "v": est[n].values})
                     .pivot_table(index="d", columns="h", values="v", aggfunc="mean").reindex(self.days)
                     for n in self.hourly_nodes}

    # ---------- daily model -------------------------------------------------------
    def _daily_rows(self, issue_days, lead):
        """Feature rows for target day d = issue + lead - 1, using data up to issue - 1."""
        out = []
        pos = self.days.get_indexer(issue_days)
        d_pos = pos + lead - 1
        ok = (pos >= 8) & (d_pos < len(self.days))
        pos, d_pos = pos[ok], d_pos[ok]
        t = self.dtemp
        s1, c1 = _doy(self.days[d_pos])
        for j, n in enumerate(self.daily_nodes):
            y = (self.daily[n] / self.scale[n]).values
            last7 = pd.Series(y).rolling(7).mean().values
            out.append(pd.DataFrame(dict(
                issue=self.days[pos], target=self.days[d_pos], node=j, lead=lead,
                t_mean=t["t_mean"].values[d_pos], t_min=t["t_min"].values[d_pos],
                t_max=t["t_max"].values[d_pos], hdd=t["hdd"].values[d_pos],
                dtype=self.dtype.values[d_pos], doy_s=s1, doy_c=c1,
                y_last=y[pos - 1], y_last7=last7[pos - 1], hdd_last=t["hdd"].values[pos - 1],
                y=y[d_pos])))
        return pd.concat(out, ignore_index=True)

    DAILY_X = ["node", "lead", "t_mean", "t_min", "t_max", "hdd", "dtype", "doy_s", "doy_c",
               "y_last", "y_last7", "hdd_last"]

    # ---------- hourly shape model ------------------------------------------------
    def _shape_rows(self, mask):
        dpos = self.days.get_indexer(self.ts_day[mask])
        s, c = _doy(self.ts_day[mask])
        return pd.DataFrame(dict(h=self.ts_hod[mask], dtype=self.dtype.values[dpos],
                                 t_mean=self.dtemp["t_mean"].values[dpos], t_h=self.temp_h[mask],
                                 doy_s=s, doy_c=c))

    # ---------- hourly customers --------------------------------------------------
    def _mp_rows(self, n, mask, issue_pos):
        """issue_pos: per row, position of the issue day (lags only up to issue - 1)."""
        g = self.grid[n].values
        dpos = self.days.get_indexer(self.ts_day[mask])
        h = self.ts_hod[mask]
        local_h = (h + C.GAS_DAY_START_HOUR) % 24
        return pd.DataFrame(dict(
            h=h, local_h=local_h, dtype=self.dtype.values[dpos], t_h=self.temp_h[mask],
            hdd=self.dtemp["hdd"].values[dpos],
            lag_last=g[issue_pos - 1, h], lag_week=g[dpos - 7, h],
            lead=dpos - issue_pos + 1))

    # ---------- replay ------------------------------------------------------------
    def replay(self, first_issue=C.FIRST_FORECAST_DAY, last_issue=None, retrain_every=C.RETRAIN_EVERY_DAYS):
        last_issue = last_issue or self.days[-C.HORIZON_DAYS]
        issues = self.days[(self.days >= first_issue) & (self.days <= last_issue)]
        all_daily = {L: self._daily_rows(self.days[8:], L) for L in range(1, C.HORIZON_DAYS + 1)}
        results = []
        for k in range(0, len(issues), retrain_every):
            block = issues[k:k + retrain_every]
            T = block[0]                              # train with everything known before T
            # daily
            tr = pd.concat([r[r["target"] < T] for r in all_daily.values()]).dropna()
            m_daily = lgb.LGBMRegressor(**LGB).fit(tr[self.DAILY_X], tr["y"], categorical_feature=["node"])
            # shape
            mask_tr = (self.ts_day < T) & np.isfinite(self.shape)
            m_shape = lgb.LGBMRegressor(**LGB).fit(self._shape_rows(mask_tr), self.shape[mask_tr])
            # hourly customers: train rows with lead 1 and 2 (lags from the corresponding issue)
            m_mp = {}
            dpos_all = self.days.get_indexer(self.ts_day)
            for n in self.hourly_nodes:
                X, Y = [], []
                for L in range(1, C.HORIZON_DAYS + 1):
                    mk = mask_tr & (dpos_all - L + 1 >= 8)
                    X.append(self._mp_rows(n, mk, dpos_all[mk] - L + 1)); Y.append(self.est[n].values[mk])
                X, Y = pd.concat(X), np.concatenate(Y)
                ok = X.notna().all(axis=1).values
                m_mp[n] = lgb.LGBMRegressor(**LGB).fit(X[ok], Y[ok])
            results.append(self._predict_block(block, m_daily, m_shape, m_mp, all_daily))
        return pd.concat(results, ignore_index=True)

    def _predict_block(self, block, m_daily, m_shape, m_mp, all_daily):
        out = []
        for L in range(1, C.HORIZON_DAYS + 1):
            rows = all_daily[L][all_daily[L]["issue"].isin(block)]
            pred = m_daily.predict(rows[self.DAILY_X]) * self.scale.values[rows["node"].values]
            dv = pd.DataFrame({"issue": rows["issue"].values, "target": rows["target"].values,
                               "node": np.array(self.daily_nodes)[rows["node"].values], "daily": pred})
            targets = dv["target"].unique()
            mask = np.isin(self.ts_day, targets)
            sh = np.clip(m_shape.predict(self._shape_rows(mask)), 1e-4, None)
            sh = pd.Series(sh).groupby(self.ts_day[mask]).transform(lambda x: x / x.sum()).values
            hourly = pd.DataFrame({"timestamp_utc": self.ts[mask], "target": self.ts_day[mask], "share": sh})
            f = hourly.merge(dv, on="target")
            f["p50"] = f["daily"] * f["share"]
            f["lead"] = L
            out.append(f[["issue", "lead", "target", "timestamp_utc", "node", "p50"]])

            dpos_all = self.days.get_indexer(self.ts_day)
            iss_pos = dpos_all[mask] - L + 1
            for n in self.hourly_nodes:
                X = self._mp_rows(n, mask, iss_pos)
                out.append(pd.DataFrame({"issue": self.days[iss_pos], "lead": L, "target": self.ts_day[mask],
                                         "timestamp_utc": self.ts[mask], "node": n,
                                         "p50": np.clip(m_mp[n].predict(X), 0, None)}))
        f = pd.concat(out, ignore_index=True)
        return f[f["issue"].isin(block)]
