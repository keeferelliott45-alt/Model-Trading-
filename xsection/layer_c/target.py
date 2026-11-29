"""Layer C target (prereg section 2): forward return over h residualized vs the equal-weight pool, cross-sectionally ranked.

Decision label t = bar open time; the bar closes at t+1h, the order fills at the close of bar t+1 (1-bar delay) and is
exited h hours later: fwd = log C[t+1+h] - log C[t+1]. Only members of the point-in-time universe at t carry a value.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def target(C: pd.DataFrame, uni: pd.DataFrame, h: int):
    """Returns (y, resid, fwd): y = percentile rank of resid - 0.5 (in [-0.5, 0.5]); resid = fwd - mean(fwd over
    members); fwd = raw forward log return (all coins). y and resid are NaN for non-members."""
    lc = np.log(C)
    fwd = lc.shift(-(h + 1)) - lc.shift(-1)
    member = uni.reindex(index=C.index, columns=C.columns).fillna(False).astype(bool)
    fm = fwd.where(member)
    resid = fm.sub(fm.mean(axis=1), axis=0)
    y = resid.rank(axis=1, pct=True) - 0.5
    return y, resid, fwd
