"""Layer A inputs (D-034): the 8 frozen inputs on a business-day calendar, each lagged by its publication lag.

All transforms are trailing-window only (no look-ahead). 252-day z-scores use an expanding window until 252 observations
exist (min 30), so the sample can start when DVOL starts (2021-04) as D-034 requires. Per-split standardisation is done
in regime.models (training rows only)."""
from __future__ import annotations

import numpy as np
import pandas as pd

INPUT_NAMES = ["vix_z", "dvol_z", "dxy_60d", "stlfsi", "fund_z30", "stable_g30", "gold_vs_btc_60d", "dfii10_chg20"]


def zscore(s: pd.Series, window: int, min_periods: int = 30) -> pd.Series:
    m = s.rolling(window, min_periods=min_periods).mean()
    sd = s.rolling(window, min_periods=min_periods).std()
    return (s - m) / sd.replace(0, np.nan)


def build_inputs(raw: dict[str, pd.Series], btc_close: pd.Series, gld_close: pd.Series, index: pd.DatetimeIndex,
                 lags: dict[str, int]) -> pd.DataFrame:
    """raw: VIXCLS, DVOL, DXY, STLFSI4, FUND (daily Deribit funding), STABLE, DFII10 keyed by observation date.
    btc_close/gld_close are closes on `index` (known at close t, lag 0). Returns the 8 inputs on `index`."""
    def L(k):
        s = raw[k].dropna().copy()
        s.index = pd.DatetimeIndex(s.index) + pd.tseries.offsets.BDay(lags[k])
        s = s[~s.index.duplicated(keep="last")].sort_index()
        return s.reindex(s.index.union(index)).ffill().reindex(index)

    vix, dvol, dxy, fsi, fund, stable, dfii = (L(k) for k in ("VIXCLS", "DVOL", "DXY", "STLFSI4", "FUND", "STABLE", "DFII10"))
    out = pd.DataFrame(index=index)
    out["vix_z"] = zscore(vix, 252)
    out["dvol_z"] = zscore(dvol, 252)
    out["dxy_60d"] = np.log(dxy / dxy.shift(60))
    out["stlfsi"] = fsi                              # weekly, forward-filled
    out["fund_z30"] = zscore(fund, 30, min_periods=20)
    out["stable_g30"] = np.log(stable / stable.shift(30))
    out["gold_vs_btc_60d"] = np.log(gld_close / gld_close.shift(60)) - np.log(btc_close / btc_close.shift(60))
    out["dfii10_chg20"] = dfii - dfii.shift(20)
    return out[INPUT_NAMES]


ONCHAIN_NAMES = ["btc_netflow_z7", "btc_mvrv_z"]


def _lag_to_index(s: pd.Series, lag: int, index: pd.DatetimeIndex) -> pd.Series:
    """Same lag mechanics as build_inputs.L: observation date + `lag` business days, forward-filled onto `index`."""
    s = s.dropna().copy()
    s.index = pd.DatetimeIndex(s.index) + pd.tseries.offsets.BDay(lag)
    s = s[~s.index.duplicated(keep="last")].sort_index()
    return s.reindex(s.index.union(index)).ffill().reindex(index)


def build_onchain_inputs(flow_in: pd.Series, flow_out: pd.Series, mvrv: pd.Series, index: pd.DatetimeIndex, lag: int = 1) -> pd.DataFrame:
    """V2-H3 (D-043): btc_netflow_z7 = 252d z-score of the trailing 7-calendar-day exchange net flow (inflow - outflow, native units);
    btc_mvrv_z = 252d z-score of MVRV. Inputs are daily (7-day sum uses days <= d), lagged `lag` business days like build_inputs, then
    z-scored on the business-day index with the same expanding-until-252 (min 30) `zscore`. Trailing windows only."""
    net7 = (flow_in - flow_out).sort_index().rolling(7, min_periods=7).sum()
    out = pd.DataFrame(index=index)
    out["btc_netflow_z7"] = zscore(_lag_to_index(net7, lag, index), 252)
    out["btc_mvrv_z"] = zscore(_lag_to_index(mvrv, lag, index), 252)
    return out[ONCHAIN_NAMES]


def sample_start(inputs: pd.DataFrame) -> pd.Timestamp:
    return inputs.dropna().index[0]
