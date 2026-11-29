"""Layer C data loading: hourly panel, point-in-time universe, funding panel (D-028(2))."""
from __future__ import annotations

import glob
from pathlib import Path

import numpy as np
import pandas as pd

from factors import v2_backtest as v2

ROOT = Path(__file__).resolve().parents[2]


def load_panel(bars_dir=None, max_coins: int | None = None):
    """Hourly frames C (close), H (high), L (low), QV (quote $ volume) for crypto symbols.

    Index = bar open time (naive UTC) on a full hourly grid. Same filename -> symbol rule and RWA exclusion as
    factors.v2_backtest.load. max_coins keeps the n symbols with the largest total dollar volume (smoke runs).
    """
    bars_dir = Path(bars_dir) if bars_dir else ROOT / "data" / "bars"
    excl = v2.rwa_symbols()
    C, H, L, QV = {}, {}, {}, {}
    for f in sorted(glob.glob(str(bars_dir / "*.parquet"))):
        s = Path(f).stem.replace("USDT", "")
        if s in excl:
            continue
        d = pd.read_parquet(f)
        d = d[~d.index.duplicated()]
        C[s], H[s], L[s] = d.c, d.h, d.l
        QV[s] = d.qv if "qv" in d else d.v * d.c
    C = pd.DataFrame(C).sort_index()
    full = pd.date_range(C.index.min(), C.index.max(), freq="h")
    C = C.reindex(full)
    H, L, QV = (pd.DataFrame(x).reindex(full)[C.columns] for x in (H, L, QV))
    if max_coins is not None and max_coins < C.shape[1]:
        keep = QV.sum().sort_values(ascending=False).index[:max_coins]
        keep = [c for c in C.columns if c in set(keep)]
        C, H, L, QV = C[keep], H[keep], L[keep], QV[keep]
    for x in (C, H, L, QV):
        x.index.name = "t"
    return C, H, L, QV


def universe(C: pd.DataFrame, QV: pd.DataFrame) -> pd.DataFrame:
    """Point-in-time top-30 by trailing 30d dollar volume, >= 60 days listed (factors.v2_backtest.pit_universe)."""
    return v2.pit_universe(C, QV, 30)


def _read_funding(src: Path, cols) -> dict:
    out = {}
    for f in sorted(glob.glob(str(src / "*.parquet"))):
        c = Path(f).stem
        if c in cols:
            s = pd.read_parquet(f)["fundingRate"]
            out[c] = s[~s.index.duplicated()].sort_index()
    return out


def funding_panel(index, cols, funding_dir=None) -> pd.DataFrame:
    """Hourly funding rate per hour. Hyperliquid hourly where present; else Bitget 8h rate / 8, forward-filled at
    most 8 hours; else NaN. Hyperliquid takes precedence per timestamp where both exist (D-028(2))."""
    base = Path(funding_dir) if funding_dir else ROOT / "data"
    index, cols = pd.DatetimeIndex(index), list(cols)
    hl = _read_funding(base / "funding", cols)
    bg = _read_funding(base / "funding_bitget", cols)
    out = pd.DataFrame(np.nan, index=index, columns=cols)
    for c in cols:
        b = bg.get(c)
        if b is not None:
            # Bitget settlement stamps are not necessarily on the hourly grid: put them on it, then ffill <= 8h.
            bh = (b / 8.0)
            bh = bh.groupby(bh.index.floor("h")).last()
            bh = bh.reindex(index.union(bh.index)).sort_index().ffill(limit=8).reindex(index)
        else:
            bh = pd.Series(np.nan, index=index)
        h = hl.get(c)
        if h is not None:
            h = h.groupby(h.index.floor("h")).last().reindex(index)
            bh = h.combine_first(bh)
        out[c] = bh.to_numpy()
    out.index.name = "t"
    return out
