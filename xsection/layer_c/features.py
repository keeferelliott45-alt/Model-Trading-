"""Layer C frozen feature set (prereg section 2). Every feature at label t uses bars with open time <= t only (bar t is
closed at t+1h, the decision time). Rolling windows use min_periods = 80% of the window."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

RET_LAGS = (1, 2, 3, 6, 12, 24, 48, 96, 168)
BASE_FEATURES = ([f"r{k}" for k in RET_LAGS]
                 + ["vol24", "vol168", "volratio", "range24", "dvolz168", "volchg6_48", "amihud24",
                    "fund_level", "fund_chg24", "beta336"])
HOUR_FEATURES = ["hour_sin", "hour_cos"]
XS_FEATURES = [f"{b}_{s}" for b in BASE_FEATURES for s in ("xsmean", "xsdev")]
ALL_FEATURES = BASE_FEATURES + XS_FEATURES + HOUR_FEATURES


def feature_names() -> list[str]:
    return list(ALL_FEATURES)


def _mp(w: int) -> int:
    return int(math.ceil(0.8 * w))


def base_frames(C, H, L, QV, F, member) -> dict[str, pd.DataFrame]:
    lc = np.log(C)
    r1 = lc.diff()
    out = {f"r{k}": lc - lc.shift(k) for k in RET_LAGS}
    out["vol24"] = r1.rolling(24, min_periods=_mp(24)).std()
    out["vol168"] = r1.rolling(168, min_periods=_mp(168)).std()
    out["volratio"] = out["vol24"] / out["vol168"]
    out["range24"] = (H.rolling(24, min_periods=_mp(24)).max() - L.rolling(24, min_periods=_mp(24)).min()) / C
    lv = np.log1p(QV)
    out["dvolz168"] = (lv - lv.rolling(168, min_periods=_mp(168)).mean()) / lv.rolling(168, min_periods=_mp(168)).std()
    out["volchg6_48"] = (np.log(QV.rolling(6, min_periods=_mp(6)).mean())
                         - np.log(QV.rolling(48, min_periods=_mp(48)).mean()))
    out["amihud24"] = (r1.abs() / QV).rolling(24, min_periods=_mp(24)).mean()
    F = F.reindex(index=C.index, columns=C.columns)
    out["fund_level"] = F
    out["fund_chg24"] = F - F.shift(24)
    pool = r1.where(member).mean(axis=1)
    cov = r1.rolling(336, min_periods=_mp(336)).cov(pool)
    out["beta336"] = cov.div(pool.rolling(336, min_periods=_mp(336)).var(), axis=0)
    return out


def build_features(C, H, L, QV, F, uni) -> pd.DataFrame:
    """Long frame indexed (t, coin), universe members only, columns = ALL_FEATURES."""
    member = uni.reindex(index=C.index, columns=C.columns).fillna(False).astype(bool)
    frames = base_frames(C, H, L, QV, F, member)
    mask = member.to_numpy()
    ti, ci = np.nonzero(mask)
    idx = pd.MultiIndex.from_arrays([C.index[ti], C.columns[ci]], names=["t", "coin"])
    cols = {}
    for name in BASE_FEATURES:
        f = frames[name].where(member)
        mean = f.mean(axis=1)
        cols[name] = f.to_numpy()[mask]
        cols[f"{name}_xsmean"] = np.repeat(mean.to_numpy(), mask.sum(axis=1))
        cols[f"{name}_xsdev"] = (f.sub(mean, axis=0)).to_numpy()[mask]
    hr = C.index.hour.to_numpy()[ti]
    cols["hour_sin"] = np.sin(2 * np.pi * hr / 24)
    cols["hour_cos"] = np.cos(2 * np.pi * hr / 24)
    return pd.DataFrame({k: cols[k] for k in ALL_FEATURES}, index=idx).astype("float32")
