"""Nested feature-stability selection (prereg section 2, D-012, D-028(4)). Runs inside one CPCV training set only."""
from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd

N_CHUNKS = 7
N_FOLDS = 6
MIN_FOLDS = 4
SUBSAMPLE = 3  # D-028(1): training rows every 3rd hour (absolute hour parity)
_EPOCH = pd.Timestamp("2000-01-01")


def lgb_params(seed: int = 0, n_estimators: int = 400) -> dict:
    """D-028(3) LightGBM hyperparameters (frozen). Selection / alpha slope use n_estimators=200 (D-028(4))."""
    return dict(n_estimators=n_estimators, learning_rate=0.03, num_leaves=31, min_child_samples=500, subsample=0.6,
                subsample_freq=1, colsample_bytree=0.6, reg_lambda=20.0, deterministic=True, force_row_wise=True,
                num_threads=4, random_state=seed, verbose=-1)


def subsample_rows(df: pd.DataFrame, step: int = SUBSAMPLE) -> pd.DataFrame:
    t = df.index.get_level_values("t")
    hours = ((t - _EPOCH) // pd.Timedelta(hours=1)).to_numpy()
    return df[hours % step == 0]


def time_chunks(timestamps, n_chunks: int = N_CHUNKS) -> list[pd.DatetimeIndex]:
    ts = pd.DatetimeIndex(sorted(pd.unique(pd.DatetimeIndex(timestamps))))
    return [ts[i] for i in np.array_split(np.arange(len(ts)), n_chunks)]


def select_features(train_rows: pd.DataFrame, feats: list[str], target_col: str, test_timestamps=None) -> list[str]:
    """train_rows: frame indexed (t, coin) holding ONLY this split's training rows. Splits the training timestamps into 7
    contiguous chunks; fold j (j=1..6) fits LightGBM (200 trees) on chunks <= j and records gain-importance ranks.
    Keeps features ranked in the top half (rank <= len(feats)//2) in >= 4 of the 6 folds."""
    t_all = train_rows.index.get_level_values("t")
    if test_timestamps is not None and len(np.intersect1d(t_all.unique(), pd.DatetimeIndex(test_timestamps))):
        raise ValueError("selection received test timestamps")
    chunks = time_chunks(t_all)
    n_top = len(feats) // 2
    counts = np.zeros(len(feats), int)
    for j in range(1, N_FOLDS + 1):
        keep = np.asarray(t_all <= chunks[j - 1][-1])
        d = subsample_rows(train_rows[keep])
        d = d[d[target_col].notna()]
        m = lgb.LGBMRegressor(**lgb_params(0, 200), importance_type="gain")
        m.fit(d[feats].to_numpy(np.float32), d[target_col].to_numpy(np.float32))
        gain = m.feature_importances_.astype(float)
        order = np.argsort(-gain, kind="stable")
        rank = np.empty(len(feats), int)
        rank[order] = np.arange(1, len(feats) + 1)
        counts += ((rank <= n_top) & (gain > 0)).astype(int)
    return [f for f, c in zip(feats, counts) if c >= MIN_FOLDS]
