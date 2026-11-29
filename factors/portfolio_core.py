"""Shared, frozen pieces of spec v2 so backtest and paper trading use identical logic."""
import numpy as np
import pandas as pd

K, BAND = 5, 4


def factor_score(rows: pd.DataFrame) -> pd.Series:
    r = rows.set_index("coin")
    f = {"momentum": r.r168 - r.r24, "reversal": -r.r24, "trend": sum(np.sign(r[c]) for c in ("r24", "r48", "r96", "r168")) / 4,
         "lowvol": -r.vol168, "illiq": -r.dvol_z}
    z = pd.DataFrame({k: (v.rank(pct=True) - 0.5) / (v.rank(pct=True) - 0.5).std() for k, v in f.items()})
    return z.mean(axis=1).dropna()


def hysteresis_target(s: pd.Series, prev: pd.Series, k: int = K, band: int = BAND) -> pd.Series:
    s = s.dropna(); n = len(s); r = s.rank(ascending=False)
    w = pd.Series(0.0, index=s.index)
    keep_l = [c for c in prev[prev > 0].index if c in r.index and r[c] <= k + band]
    keep_s = [c for c in prev[prev < 0].index if c in r.index and r[c] > n - k - band]
    longs = keep_l + [c for c in r.sort_values().index if c not in keep_l and c not in keep_s][: max(k - len(keep_l), 0)]
    shorts = keep_s + [c for c in r.sort_values(ascending=False).index if c not in longs and c not in keep_s][: max(k - len(keep_s), 0)]
    w[longs[:k]] = 1 / k; w[shorts[:k]] = -1 / k
    return w
