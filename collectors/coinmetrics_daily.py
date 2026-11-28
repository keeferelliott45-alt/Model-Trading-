"""CoinMetrics community daily price / reported spot volume / est. market cap for ALL covered assets (incl. dead coins)."""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import requests

OUT = Path(__file__).resolve().parents[1] / "data" / "cm_daily.parquet"
API = "https://community-api.coinmetrics.io/v4"


def assets_with(metric: str = "PriceUSD") -> list[str]:
    for m in requests.get(f"{API}/catalog/metrics", timeout=60).json()["data"]:
        if m["metric"] == metric:
            return next(f["assets"] for f in m["frequencies"] if f["frequency"] == "1d")
    return []


def run(start: str = "2017-01-01", batch: int = 40) -> int:
    assets = assets_with()
    frames = []
    for i in range(0, len(assets), batch):
        a = ",".join(assets[i:i + batch])
        tok = None
        while True:
            prm = {"assets": a, "metrics": "PriceUSD,volume_reported_spot_usd_1d,CapMrktEstUSD", "frequency": "1d",
                   "start_time": start, "page_size": 10000, "ignore_unsupported_errors": "true", "ignore_forbidden_errors": "true"}
            if tok:
                prm["next_page_token"] = tok
            for k in range(4):
                try:
                    r = requests.get(f"{API}/timeseries/asset-metrics", params=prm, timeout=(10, 90)); r.raise_for_status(); j = r.json(); break
                except Exception:  # noqa: BLE001
                    time.sleep(2 * (k + 1)); j = None
            if not j:
                break
            frames.append(pd.DataFrame(j["data"]))
            tok = j.get("next_page_token")
            if not tok:
                break
        print(f"batch {i // batch + 1}/{-(-len(assets) // batch)}", flush=True)
    df = pd.concat(frames, ignore_index=True)
    df["time"] = pd.to_datetime(df.time.str[:10])
    for c in ("PriceUSD", "volume_reported_spot_usd_1d", "CapMrktEstUSD"):
        df[c] = pd.to_numeric(df.get(c), errors="coerce")
    df = df[["asset", "time", "PriceUSD", "volume_reported_spot_usd_1d", "CapMrktEstUSD"]]
    OUT.parent.mkdir(exist_ok=True)
    df.to_parquet(OUT)
    return len(df)


if __name__ == "__main__":
    print(run(), "rows")
