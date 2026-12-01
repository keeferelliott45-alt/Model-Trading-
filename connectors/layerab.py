"""Shared daily data + cost context for Layers A and B (T4.1/T4.2, D-034). Downloads are cached under data/layerAB/ (gitignored).

Calendar: Mon-Fri business days. Only fully closed daily bars are used (today's bar is dropped). Decision at close of row t,
fill at close of row t+1, earned return = C[t+2]/C[t+1]-1 (`period_returns`), exactly the 1-bar-delay convention of the harness.
"""
from __future__ import annotations

import hashlib
import time
from pathlib import Path

import numpy as np
import pandas as pd

from connectors.sources import macro
from connectors.sources.funding_connector import fetch_funding
from validation.costs import CostModel

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "layerAB"
BASKET9 = ["BTC", "ETH", "CRWV", "MU", "AMD", "AVGO", "CEG", "DLR", "FCX"]  # Layer A risk-on basket (D-014)
BASKET11 = BASKET9 + ["GLD", "SLV"]  # Layer B universe
BASKET_V2 = ["BTC", "ETH", "CRWV", "AMD", "AVGO", "CEG", "GLD", "SLV", "IREN"]  # v2 basket (D-038)
YF = {"BTC": "BTC-USD", "ETH": "ETH-USD"}
HL = ("BTC", "ETH")
PPY = 252  # business-day calendar
CAPITAL = 100_000  # D-022
START = "2016-01-01"


def _today() -> pd.Timestamp:
    return pd.Timestamp.now("UTC").tz_localize(None).normalize()


def yf_panel(tickers, start=START, tag="px", max_age_h=20) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(close, volume) frames, naive daily index, only closed bars (dates < today UTC)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    key = f"{tag}_{hashlib.md5(",".join(tickers).encode()).hexdigest()[:10]}"
    pc, pv = CACHE / f"{key}_close.parquet", CACHE / f"{key}_vol.parquet"
    if pc.exists() and pv.exists() and (time.time() - pc.stat().st_mtime) / 3600 < max_age_h:
        return pd.read_parquet(pc), pd.read_parquet(pv)
    import yfinance as yf
    d = None
    for a in range(4):
        try:
            d = yf.download(list(tickers), start=start, progress=False, auto_adjust=True, threads=False)
            if len(d):
                break
        except Exception:  # noqa: BLE001
            time.sleep(5 * (a + 1))
    if d is None or not len(d):
        raise RuntimeError("yfinance download failed")
    C, V = d["Close"].copy(), d["Volume"].copy()
    for x in (C, V):
        x.index = pd.to_datetime(x.index).tz_localize(None).normalize()
    C, V = C[C.index < _today()], V[V.index < _today()]
    C.to_parquet(pc)
    V.to_parquet(pv)
    return C, V


def to_bdays(x: pd.DataFrame | pd.Series, limit=5):
    """Reindex to the Mon-Fri calendar; holidays carry the last close (volume handled by caller)."""
    idx = pd.bdate_range(x.index.min(), x.index.max())
    return x.reindex(x.index.union(idx)).ffill(limit=limit).reindex(idx)


def basket_panel(names=BASKET11):
    """Close and USD volume for the named basket on a business-day calendar, columns = short names."""
    inv = {YF.get(n, n): n for n in names}
    C, V = yf_panel(list(inv))
    C, V = C.rename(columns=inv)[list(names)], V.rename(columns=inv)[list(names)]
    idx = pd.bdate_range(C.index.min(), C.index.max())
    Cb = C.reindex(C.index.union(idx)).ffill(limit=5).reindex(idx)
    # crypto Yahoo volume is already USD per day; equities: shares x close (D-034). Holidays: no volume.
    usd = V * C
    for n in HL:
        if n in V:
            usd[n] = V[n]
    Vb = usd.reindex(idx)
    return Cb, Vb


def funding_daily(name: str) -> pd.Series:
    """Calendar-day funding fraction paid by a long: Hyperliquid hourly (summed per day) where available, else Deribit 8h x 3."""
    CACHE.mkdir(parents=True, exist_ok=True)
    der = fetch_funding(f"{name}-PERPETUAL", "2019-01-01", cache_dir=str(CACHE)) * 3.0
    der.index = pd.to_datetime(der.index)
    p = ROOT / "data" / "funding" / f"{name}.parquet"
    out = der.copy()
    if p.exists():
        h = pd.read_parquet(p)["fundingRate"]
        h = h.groupby(pd.DatetimeIndex(h.index).normalize()).sum()
        out = out.reindex(out.index.union(h.index))
        out.loc[h.index] = h
    return out.sort_index().rename(name)


def funding_windows(F_cal: pd.DataFrame, index: pd.DatetimeIndex, offset: int) -> pd.DataFrame:
    """Funding earned by the position decided at row t and filled at t+offset: calendar-day funding in (date[t+offset], date[t+offset+1]]."""
    full = pd.date_range(min(F_cal.index.min(), index.min()), max(F_cal.index.max(), index.max()), freq="D")
    cum = F_cal.reindex(full).fillna(0.0).cumsum()
    d0 = pd.Series(index).shift(-offset)
    d1 = pd.Series(index).shift(-(offset + 1))
    ok = d0.notna() & d1.notna()
    out = pd.DataFrame(0.0, index=index, columns=F_cal.columns)
    a = cum.reindex(pd.DatetimeIndex(d0[ok])).to_numpy()
    b = cum.reindex(pd.DatetimeIndex(d1[ok])).to_numpy()
    out.loc[index[ok.to_numpy()]] = b - a
    return out


def period_returns(C: pd.DataFrame, offset: int = 1) -> pd.DataFrame:
    """R[t] = C[t+offset+1]/C[t+offset]-1: decided at close t, filled at t+offset (offset=1 standard, 2 = +1 extra bar)."""
    return C.shift(-(offset + 1)) / C.shift(-offset) - 1.0


def cost_context(C: pd.DataFrame, V: pd.DataFrame, names, hl=HL, with_funding=True):
    """CostModel, sigma_daily, adv_usd (trailing 30d, through close t) and funding windows for offsets 1 and 2."""
    venue = {n: ("hyperliquid" if n in hl else "other") for n in names}
    cm = CostModel(venue, capital=CAPITAL, periods_per_year=PPY)
    r = C[names].pct_change()
    sigma = r.rolling(30, min_periods=20).std()
    adv = V[names].where(V[names] > 0).rolling(30, min_periods=10).mean().ffill().fillna(1e15)
    f1 = f2 = None
    if with_funding and any(n in hl for n in names):
        F = pd.concat([funding_daily(n) for n in names if n in hl], axis=1)
        f1 = funding_windows(F, C.index, 1).reindex(columns=names, fill_value=0.0)
        f2 = funding_windows(F, C.index, 2).reindex(columns=names, fill_value=0.0)
    return cm, sigma, adv, f1, f2


def macro_series() -> dict[str, pd.Series]:
    """Raw (unlagged) macro series for Layer A, cached by connectors.sources.macro under cache/ (dates = observation dates)."""
    out = {
        "VIXCLS": macro.fred("VIXCLS"), "STLFSI4": macro.fred("STLFSI4"), "DFII10": macro.fred("DFII10"),
        "DXY": macro.yf_close("DX-Y.NYB"), "DVOL": macro.deribit_dvol("BTC"), "STABLE": macro.stablecoin_supply(),
        "FUND": funding_daily_deribit_btc(),
    }
    return out


def funding_daily_deribit_btc() -> pd.Series:
    s = fetch_funding("BTC-PERPETUAL", "2019-01-01", cache_dir=str(CACHE))
    s.index = pd.to_datetime(s.index)
    return s.rename("FUND")


# publication lags in business days (connectors/sources/macro.py REGISTRY; FRED daily 1d, STLFSI4 7d, DXY 1d, DVOL 1d, stablecoins 1d)
LAGS = {"VIXCLS": 1, "STLFSI4": 7, "DFII10": 1, "DXY": 1, "DVOL": 1, "STABLE": 1, "FUND": 1}


def lagged_to_calendar(s: pd.Series, lag: int, index: pd.DatetimeIndex) -> pd.Series:
    """As-of value usable at close of each calendar row: observation date + publication lag, forward-filled."""
    s = s.dropna().copy()
    s.index = pd.DatetimeIndex(s.index) + pd.tseries.offsets.BDay(lag)
    s = s[~s.index.duplicated(keep="last")].sort_index()
    full = s.index.union(index)
    return s.reindex(full).ffill().reindex(index)
