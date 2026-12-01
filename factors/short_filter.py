"""V2-H8 short-side risk control (pure functions).

Rule: a coin may be SHORTED only if (a) its first bar in our data is >= min_age_days before the decision time and
(b) it ranks in the top_n by trailing 30-day dollar volume among the point-in-time universe members at that time.
Each short is capped at `cap` (5%) of the book's gross (sum |w| of the UNFILTERED row). Weight removed by the filter or the cap
is NOT redistributed. Longs are never touched. Row-wise: row t of the output depends only on row t of the inputs.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_AGE_DAYS = 180
TOP_N = 20
CAP = 0.05
DV_WINDOW_H = 24 * 30
DV_MIN_H = 24 * 20


def first_bar(C: pd.DataFrame) -> pd.Series:
    """First timestamp with a valid close per coin (NaT if none)."""
    return C.apply(lambda s: s.first_valid_index())


def trailing_dollar_volume(QV: pd.DataFrame) -> pd.DataFrame:
    """Trailing 30-day dollar volume on an hourly panel, window ending at (and including) row t; same construction as the PIT universe."""
    return QV.rolling(DV_WINDOW_H, min_periods=DV_MIN_H).sum()


def short_allowed(index, first_bars: pd.Series, dollar_vol: pd.DataFrame, universe: pd.DataFrame,
                  min_age_days: int = MIN_AGE_DAYS, top_n: int = TOP_N) -> pd.DataFrame:
    """Boolean (index x coins): True where a short is permitted at that decision time."""
    index = pd.DatetimeIndex(index)
    cols = dollar_vol.columns
    dv = dollar_vol.reindex(index)
    uni = universe.reindex(index=index, columns=cols).fillna(False).astype(bool)
    rank = dv.where(uni).rank(axis=1, ascending=False)
    fb = pd.to_datetime(first_bars.reindex(cols))
    age_ok = pd.DataFrame(
        (index.to_numpy()[:, None] - fb.to_numpy()[None, :]) >= np.timedelta64(min_age_days, "D"), index=index, columns=cols)
    return (rank <= top_n) & age_ok & uni


def filter_shorts(weights: pd.DataFrame, allowed: pd.DataFrame, cap: float = CAP) -> pd.DataFrame:
    """Zero shorts that are not allowed, cap remaining shorts at cap x gross (gross = sum|w| of the unfiltered row). Longs untouched,
    nothing redistributed. Never creates or enlarges a short."""
    W = weights.astype(float)
    A = allowed.reindex(index=W.index, columns=W.columns).fillna(False).astype(bool)
    gross = W.abs().sum(axis=1)
    short = W < 0
    kept = W.where(~short | A, 0.0)
    floor = -(cap * gross).to_numpy()[:, None] * np.ones((1, W.shape[1]))
    capped = np.where(short & A, np.maximum(kept.to_numpy(), floor), kept.to_numpy())
    return pd.DataFrame(capped, index=W.index, columns=W.columns)
