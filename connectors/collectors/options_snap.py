"""Forward-only options snapshot collector (D-048 task 3). Point-in-time option chains cannot be backfilled for free, so this only records what is live now.

Sources (no keys, default headers):
- Yahoo option chains for AMD, AVGO, CEG, CRWV, IREN, GLD, SLV: every expiry within 90 days, every strike, via yfinance when it is installed and returns data, else the
  query2 JSON endpoint.
- Deribit public API for BTC and ETH options (`get_book_summary_by_currency`, kind=option) plus the DVOL index (`get_volatility_index_data`).

Output: data/options_snaps/YYYY-MM-DD/<source>_<ticker>.parquet with a `snapshot_utc` column. A file is never overwritten: if the name exists for that date the new file
gets a `_HHMMSS` suffix. A source that fails is reported and skipped; the others still run. Fake-money research data only; no trial, no signal.

Run: python3 connectors/collectors/options_snap.py [--only yahoo|deribit]
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "options_snaps"
YAHOO_TICKERS = ["AMD", "AVGO", "CEG", "CRWV", "IREN", "GLD", "SLV"]
DERIBIT_CCY = ["BTC", "ETH"]
MAX_DTE = 90
COLS = ["snapshot_utc", "source", "underlying", "contract", "type", "expiry", "dte", "strike", "bid", "ask", "last", "iv", "open_interest", "volume", "underlying_price"]
Q2 = "https://query2.finance.yahoo.com/v7/finance/options/{t}"
DERIBIT = "https://www.deribit.com/api/v2/public/"


def utcnow() -> pd.Timestamp:
    return pd.Timestamp.now("UTC").tz_localize(None).floor("s")


def _get(url, params=None, tries=4):
    last = None
    for a in range(tries):
        try:
            r = requests.get(url, params=params, timeout=(10, 40))
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 ** a)
    raise RuntimeError(f"{url}: {last}")


# ------------------------------------------------------------------------------------------------ normalisers (offline-testable)
def norm_yahoo_rows(rows: list[dict], ticker: str, expiry: pd.Timestamp, spot: float | None, snap: pd.Timestamp, typ: str) -> pd.DataFrame:
    """rows = Yahoo `calls` / `puts` dicts (query2 names)."""
    out = pd.DataFrame({
        "snapshot_utc": snap, "source": "yahoo", "underlying": ticker, "contract": [r.get("contractSymbol") for r in rows], "type": typ, "expiry": expiry,
        "dte": (expiry.normalize() - snap.normalize()).days, "strike": [r.get("strike") for r in rows], "bid": [r.get("bid") for r in rows],
        "ask": [r.get("ask") for r in rows], "last": [r.get("lastPrice") for r in rows], "iv": [r.get("impliedVolatility") for r in rows],
        "open_interest": [r.get("openInterest") for r in rows], "volume": [r.get("volume") for r in rows], "underlying_price": spot})
    for c in ("strike", "bid", "ask", "last", "iv", "open_interest", "volume", "underlying_price"):
        out[c] = pd.to_numeric(out[c], errors="coerce").astype("float64")
    return out[COLS]


def norm_deribit(result: list[dict], ccy: str, snap: pd.Timestamp) -> pd.DataFrame:
    rec = []
    for r in result:
        m = re.match(r"^([A-Z]+)-(\d{1,2}[A-Z]{3}\d{2})-(\d+(?:\.\d+)?)-([CP])$", str(r.get("instrument_name", "")))
        if not m:
            continue
        exp = pd.Timestamp(dt.datetime.strptime(m.group(2), "%d%b%y")) + pd.Timedelta(hours=8)   # Deribit options expire 08:00 UTC
        rec.append({"snapshot_utc": snap, "source": "deribit", "underlying": ccy, "contract": r["instrument_name"], "type": "call" if m.group(4) == "C" else "put",
                    "expiry": exp, "dte": (exp.normalize() - snap.normalize()).days, "strike": float(m.group(3)), "bid": r.get("bid_price"), "ask": r.get("ask_price"),
                    "last": r.get("last"), "iv": r.get("mark_iv"), "open_interest": r.get("open_interest"), "volume": r.get("volume"),
                    "underlying_price": r.get("underlying_price")})
    df = pd.DataFrame(rec, columns=COLS)
    for c in ("strike", "bid", "ask", "last", "iv", "open_interest", "volume", "underlying_price"):
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float64")
    return df


def norm_dvol(data: list[list], ccy: str, snap: pd.Timestamp) -> pd.DataFrame:
    df = pd.DataFrame(data, columns=["ts_ms", "open", "high", "low", "close"])
    df["bar_utc"] = pd.to_datetime(df["ts_ms"], unit="ms")
    df.insert(0, "snapshot_utc", snap)
    df.insert(1, "currency", ccy)
    return df.drop(columns="ts_ms")


# ------------------------------------------------------------------------------------------------ fetchers
def fetch_yahoo(ticker: str, snap: pd.Timestamp) -> pd.DataFrame:
    parts = []
    try:
        import yfinance as yf
        t = yf.Ticker(ticker)
        exps = list(t.options)
        if exps:
            spot = None
            try:
                spot = float(t.fast_info["lastPrice"])
            except Exception:  # noqa: BLE001
                pass
            for e in exps:
                ex = pd.Timestamp(e)
                if (ex.normalize() - snap.normalize()).days > MAX_DTE:
                    continue
                oc = t.option_chain(e)
                for typ, f in (("call", oc.calls), ("put", oc.puts)):
                    parts.append(norm_yahoo_rows(f.to_dict("records"), ticker, ex, spot, snap, typ))
    except Exception:  # noqa: BLE001
        parts = []
    if not parts:                                    # fallback: query2 JSON, default headers
        j = _get(Q2.format(t=ticker))["optionChain"]["result"][0]
        spot = j.get("quote", {}).get("regularMarketPrice")
        for e in j["expirationDates"]:
            ex = pd.Timestamp(e, unit="s")
            if (ex.normalize() - snap.normalize()).days > MAX_DTE:
                continue
            o = _get(Q2.format(t=ticker), params={"date": e})["optionChain"]["result"][0]["options"][0]
            for typ, key in (("call", "calls"), ("put", "puts")):
                parts.append(norm_yahoo_rows(o.get(key, []), ticker, ex, spot, snap, typ))
            time.sleep(0.3)
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=COLS)


def fetch_deribit(ccy: str, snap: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    res = _get(DERIBIT + "get_book_summary_by_currency", {"currency": ccy, "kind": "option"})["result"]
    end = int(time.time() * 1000)
    dv = _get(DERIBIT + "get_volatility_index_data", {"currency": ccy, "resolution": "1D", "start_timestamp": end - 14 * 86_400_000, "end_timestamp": end})["result"]["data"]
    return norm_deribit(res, ccy, snap), norm_dvol(dv, ccy, snap)


# ------------------------------------------------------------------------------------------------ writing
def write_snapshot(df: pd.DataFrame, source: str, name: str, root: Path = OUT, snap: pd.Timestamp | None = None) -> Path:
    """data/options_snaps/YYYY-MM-DD/<source>_<name>.parquet, or `..._HHMMSS.parquet` when that name already exists (never overwrites)."""
    snap = snap if snap is not None else utcnow()
    d = root / snap.strftime("%Y-%m-%d")
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{source}_{name}.parquet"
    if p.exists():
        p = d / f"{source}_{name}_{snap.strftime('%H%M%S')}.parquet"
        k = 1
        while p.exists():                             # two runs inside the same second
            p = d / f"{source}_{name}_{snap.strftime('%H%M%S')}_{k}.parquet"
            k += 1
    df.to_parquet(p, index=False)
    return p


def run(only: str | None = None, root: Path = OUT) -> dict:
    snap = utcnow()
    counts: dict[str, object] = {}
    if only in (None, "yahoo"):
        for t in YAHOO_TICKERS:
            try:
                df = fetch_yahoo(t, snap)
                if len(df):
                    write_snapshot(df, "yahoo", t, root, snap)
                counts[f"yahoo_{t}"] = len(df)
            except Exception as e:  # noqa: BLE001
                counts[f"yahoo_{t}"] = f"FAILED: {str(e)[:100]}"
    if only in (None, "deribit"):
        for c in DERIBIT_CCY:
            try:
                ch, dv = fetch_deribit(c, snap)
                write_snapshot(ch, "deribit", c, root, snap)
                write_snapshot(dv, "deribit", f"dvol_{c}", root, snap)
                counts[f"deribit_{c}"], counts[f"deribit_dvol_{c}"] = len(ch), len(dv)
            except Exception as e:  # noqa: BLE001
                counts[f"deribit_{c}"] = f"FAILED: {str(e)[:100]}"
    return counts


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["yahoo", "deribit"])
    res = run(ap.parse_args().only)
    for k, v in res.items():
        print(f"{k}: {v}")
    sys.exit(0)
