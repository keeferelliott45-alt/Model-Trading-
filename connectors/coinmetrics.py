"""CoinMetrics community API (free, no key) BTC on-chain series for Layer A V2-H3 (D-043). Cached under data/layerAB/.

Metrics: FlowInExNtv, FlowOutExNtv (exchange inflow/outflow, native units), CapMVRVCur (MVRV). Default headers, no key.
Values are as served today (not point-in-time vintages): see reports/v2_h3.md caveats."""
from __future__ import annotations

import time

import pandas as pd
import requests

from connectors import layerab as L

URL = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
METRICS = ["FlowInExNtv", "FlowOutExNtv", "CapMVRVCur"]


def fetch_btc_onchain(start: str = L.START, max_age_h: float = 20, cache_dir=None) -> pd.DataFrame:
    """Daily frame (date index = observation day, columns = METRICS, floats). Raises if a metric is not returned."""
    cache = (cache_dir or L.CACHE)
    cache.mkdir(parents=True, exist_ok=True)
    p = cache / "coinmetrics_btc_onchain.csv"
    if p.exists() and (time.time() - p.stat().st_mtime) / 3600 < max_age_h:
        return pd.read_csv(p, index_col=0, parse_dates=True)
    params = {"assets": "btc", "metrics": ",".join(METRICS), "frequency": "1d", "start_time": start, "page_size": 10000}
    rows, url = [], URL
    while url:
        r = requests.get(url, params=params if url == URL else None, timeout=(10, 90))
        r.raise_for_status()
        j = r.json()
        rows += j["data"]
        url = j.get("next_page_url")
    df = pd.DataFrame(rows)
    missing = [m for m in METRICS if m not in df.columns]
    if missing:
        raise RuntimeError(f"CoinMetrics community tier did not return {missing}")
    df.index = pd.to_datetime(df["time"]).dt.tz_localize(None).dt.normalize()
    out = df[METRICS].astype(float)
    out.index.name = "date"
    out = out[~out.index.duplicated(keep="last")].sort_index()
    out.to_csv(p)
    return out
