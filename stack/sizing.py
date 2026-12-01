"""V2-H7 Hull-style bounded-Kelly sizing for a multi-sleeve book (pure functions).

Everything is causal: a statistic used at row t is computed from returns realised by the close of row t, i.e. rows <= t - lag
(lag=2 by default: a row's return is earned after its decision stamp, 1-bar fill delay + 1 bar holding).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MU_WIN, VAR_WIN = 252, 63
MU_MIN, VAR_MIN = 126, 63        # fewer observations -> multiplier 1 (plain book)
SMOOTH = 0.75
LAG = 2
TARGET_VOL = 0.10
PPY = 252
VOL_SPAN, VOL_MIN = 60, 40
MAX_LEVERAGE = 3.0
K_GRID, S_GRID = (0.5, 1.0), (50.0, 100.0)
COMBOS = [(k, s) for k in K_GRID for s in S_GRID]


def sleeve_multiplier(r: pd.Series, k: float, s: float, lag: int = LAG, smooth: float = SMOOTH) -> pd.Series:
    """m = clip(1 + k*tanh(mu/(sigma2*s)), 0, 2), mu = trailing 252-row mean, sigma2 = trailing 63-row variance (both lagged `lag` rows);
    new = smooth*m + (1-smooth)*previous (previous starts at 1). Undefined statistics -> raw m = 1."""
    mu = r.rolling(MU_WIN, min_periods=MU_MIN).mean().shift(lag)
    var = r.rolling(VAR_WIN, min_periods=VAR_MIN).var().shift(lag)
    z = mu / (var * s)
    raw = (1.0 + k * np.tanh(z)).clip(0.0, 2.0)
    raw = raw.where(np.isfinite(raw), 1.0).fillna(1.0)
    out = np.empty(len(raw))
    prev = 1.0
    for i, v in enumerate(raw.to_numpy()):
        prev = smooth * v + (1.0 - smooth) * prev
        out[i] = prev
    return pd.Series(out, index=r.index)


def ewma_vol(r: pd.Series, lag: int = LAG, ppy: int = PPY) -> pd.Series:
    """Annualised 60-row EWMA vol of r, using rows <= t - lag."""
    return (r.ewm(span=VOL_SPAN, min_periods=VOL_MIN).std() * np.sqrt(ppy)).shift(lag)


def risk_weights(R: pd.DataFrame, lag: int = LAG) -> pd.DataFrame:
    """Inverse-vol sleeve weights summing to 1 (equal risk contribution when sleeves are uncorrelated); NaN until every vol exists."""
    iv = 1.0 / pd.DataFrame({c: ewma_vol(R[c], lag) for c in R.columns})
    return iv.div(iv.sum(axis=1), axis=0)


def combine(R: pd.DataFrame, k: float | None = None, s: float | None = None, lag: int = LAG, target: float = TARGET_VOL,
            max_leverage: float = MAX_LEVERAGE) -> dict:
    """R: sleeve net returns (rows = decision labels, columns = sleeves). k=None -> `plain` (multipliers 1).
    Combined book = sum_i w_i * m_i * R_i, then scaled by target / ewma_vol(unscaled combined) (capped at max_leverage).
    Rows before every statistic exists are NaN. Returns dict(net, mult, w, scale)."""
    mult = pd.DataFrame({c: (pd.Series(1.0, index=R.index) if k is None else sleeve_multiplier(R[c], k, s, lag)) for c in R.columns})
    w = risk_weights(R, lag)
    raw = (w * mult * R).sum(axis=1, min_count=len(R.columns))
    raw = raw.where(w.notna().all(axis=1))
    scale = (target / ewma_vol(raw, lag)).clip(upper=max_leverage)
    return {"net": raw * scale, "mult": mult, "w": w, "scale": scale}


def sharpe(x, ppy: int = PPY) -> float:
    v = np.asarray(x, float)
    v = v[~np.isnan(v)]
    sd = v.std(ddof=1) if len(v) > 1 else np.nan
    return float(v.mean() / sd * np.sqrt(ppy)) if sd and sd > 0 else 0.0


def choose_ks(nets: dict, train_idx) -> tuple:
    """nets: {(k, s): net Series (positional rows)}. Returns the (k, s) with the highest Sharpe on the TRAIN positions only (ties -> first)."""
    best, best_sr = None, -np.inf
    for ks, n in nets.items():
        sr = sharpe(n.to_numpy(float)[train_idx])
        if sr > best_sr:
            best, best_sr = ks, sr
    return best
