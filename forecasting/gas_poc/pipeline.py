"""The forecasting pipeline as one call, used by run.py and by the OET service."""
import numpy as np

from .dataio import load_inputs
from .estimate import past_hour_estimates
from .forecast import Forecaster
from . import shapes
from .margins import add_margins
from .timeutil import hour_of_gas_day
from .timeutil import daily_temperature


def build(data_dir=None, first_issue=None, last_issue=None, pooled_variant=False, log=print):
    """Inputs -> past-hour estimates -> replayed 48 h forecasts with P10/P50/P90.

    Returns dict(inp, est, daily, shape, share_profiled, forecasts).
    """
    inp = load_inputs(data_dir)
    est, daily, shape, share_profiled, variants, gdaily, _ = past_hour_estimates(inp, return_variants=True)
    log(f"[1-2] past-hour estimates: {est.shape[0]} hours x {est.shape[1]} nodes")

    F = Forecaster(inp, est, daily, shape)
    kw = {}
    if first_issue is not None:
        kw["first_issue"] = first_issue
    if last_issue is not None:
        kw["last_issue"] = last_issue
    f = F.replay(**kw)
    log(f"[3] forecasts replayed: {f['issue'].nunique()} issues")

    dtemp = daily_temperature(inp["temp"])
    daily_nodes = list(daily.columns)
    tags = [""] + (["_pooled"] if pooled_variant else [])
    for tag in tags:
        f = add_margins(f, est, daily_nodes, dtemp, banded=(tag == ""), tag=tag)
        f[f"p10{tag}"] = np.minimum(f[f"p10{tag}"], f["p50"])
        f[f"p90{tag}"] = np.maximum(f[f"p90{tag}"], f["p50"])
    log("[3] calibrated margins added")
    f = shapes.allocation_margin(f, gdaily, daily_nodes, hour_of_gas_day)
    f = shapes.combine(f)
    log("[3] allocation margin per GR added")
    return dict(inp=inp, est=est, daily=daily, shape=shape, share_profiled=share_profiled, forecasts=f,
                variants=variants, gdaily=gdaily)
