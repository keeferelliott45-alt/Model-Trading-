"""Features and labels for the V2-H9 leaderboard. Everything at row t uses closes at rows <= t only (bars are fully closed daily bars).

Base features per asset (9): returns over 5/21/63/126/252 rows, realized daily vol over 21/63 rows, 21d return / 21d vol, distance from the 200d MA.
Full vector (27) = base + cross-sectional mean of each base feature + the asset's deviation from that mean (across assets available at t).
An asset is available at t only when all 9 base features exist (listing + 252 rows; no backfill).
Labels: decided at close t, filled at close t+1, held h rows: y_h[t] = C[t+1+h]/C[t+1] - 1, cross-sectionally demeaned over available assets.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

BASE = ["r5", "r21", "r63", "r126", "r252", "vol21", "vol63", "r21_over_vol21", "dist_ma200"]
NAMES = BASE + [f"{b}_csmean" for b in BASE] + [f"{b}_csdev" for b in BASE]
H_MAIN = 21
FILL_DELAY = 1


def base_features(C: pd.DataFrame) -> np.ndarray:
    """(T, A, 9) array; NaN where any base feature is missing for that asset-row."""
    r1 = C.pct_change(fill_method=None)
    f = {f"r{k}": C / C.shift(k) - 1.0 for k in (5, 21, 63, 126, 252)}
    f["vol21"] = r1.rolling(21, min_periods=21).std()
    f["vol63"] = r1.rolling(63, min_periods=63).std()
    f["r21_over_vol21"] = f["r21"] / (f["vol21"] + 1e-8)
    f["dist_ma200"] = C / C.rolling(200, min_periods=200).mean() - 1.0
    X = np.stack([f[b].to_numpy(float) for b in BASE], axis=2)
    bad = np.isnan(X).any(axis=2)
    X[bad] = np.nan
    return X


def build_features(C: pd.DataFrame) -> np.ndarray:
    """(T, A, 27) feature array (NaN rows for unavailable asset-days)."""
    X = base_features(C)
    avail = ~np.isnan(X[:, :, 0])
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            mean = np.nanmean(X, axis=1, keepdims=True)  # (T,1,9) over available assets
    dev = X - mean
    out = np.concatenate([X, np.broadcast_to(mean, X.shape).copy(), dev], axis=2)
    out[~avail] = np.nan
    return out


def forward_labels(C: pd.DataFrame, avail: np.ndarray, h: int = H_MAIN, delay: int = FILL_DELAY) -> np.ndarray:
    """(T, A) cross-sectionally demeaned forward return y_h[t] = C[t+delay+h]/C[t+delay]-1 over assets available at t."""
    import warnings
    y = (C.shift(-(delay + h)) / C.shift(-delay) - 1.0).to_numpy(float)
    y = np.where(avail, y, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        m = np.nanmean(y, axis=1, keepdims=True)
    return y - m


def month_end_rows(index: pd.DatetimeIndex) -> np.ndarray:
    """Integer positions of the last row of each calendar month (last business day)."""
    s = pd.Series(np.arange(len(index)), index=index)
    return s.groupby(index.to_period("M")).max().to_numpy()


def newly_matured(rows: np.ndarray, pos_prev: int, pos_cur: int, h: int = H_MAIN, delay: int = FILL_DELAY, min_row: int = 0) -> np.ndarray:
    """Rows s whose label window closed strictly before decision row pos_cur and not before pos_prev: pos_prev <= s+delay+h < pos_cur."""
    end = rows + delay + h
    return rows[(end >= pos_prev) & (end < pos_cur) & (rows >= min_row)]
