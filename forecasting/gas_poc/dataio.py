"""Load the Areti-like input files (synthetic now, real data later with the same columns)."""
import pandas as pd

from . import config as C


def load_inputs(data_dir=None):
    d = data_dir or C.DATA
    ts = lambda df: df.assign(timestamp_utc=pd.to_datetime(df["timestamp_utc"], utc=True))
    gd = lambda df: df.assign(gas_day=pd.to_datetime(df["gas_day"]))
    return dict(
        nodes=pd.read_csv(d / "nodes.csv"),
        customers=pd.read_csv(d / "customers.csv"),
        daily_readings=gd(pd.read_csv(d / "daily_readings.csv")),
        mp_hourly=ts(pd.read_csv(d / "mp_hourly.csv")),
        mp_daily=gd(pd.read_csv(d / "mp_daily.csv")),
        remi=ts(pd.read_csv(d / "remi_hourly.csv")),
        temp=ts(pd.read_csv(d / "temperature_hourly.csv")),
    )
