"""Probability of Backtest Overfitting via CSCV (Bailey, Borwein, Lopez de Prado, Zhu 2017). Sharpe uses ddof=1; rank 1 = worst."""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd


def pbo(returns_matrix: pd.DataFrame, n_blocks: int = 16) -> dict:
    X = np.asarray(returns_matrix, float)
    T, K = X.shape
    size = T // n_blocks
    X = X[T - size * n_blocks:]
    B = X.reshape(n_blocks, size, K)
    s1 = B.sum(axis=1)            # (blocks, K)
    s2 = (B**2).sum(axis=1)

    def sharpe(idx):
        n = size * len(idx)
        s = s1[list(idx)].sum(axis=0)
        q = s2[list(idx)].sum(axis=0)
        mean = s / n
        var = (q - n * mean**2) / (n - 1)
        return mean / np.sqrt(np.maximum(var, 1e-300))

    all_blocks = set(range(n_blocks))
    lambdas, best_oos = [], []
    for is_idx in combinations(range(n_blocks), n_blocks // 2):
        oos_idx = sorted(all_blocks - set(is_idx))
        sr_is = sharpe(is_idx)
        sr_oos = sharpe(oos_idx)
        best = int(np.argmax(sr_is))
        rank = (sr_oos < sr_oos[best]).sum() + 1  # 1..K
        w = rank / (K + 1)
        lambdas.append(np.log(w / (1 - w)))
        best_oos.append(sr_oos[best])
    lam = np.array(lambdas)
    return {"pbo": float(np.mean(lam <= 0)), "n_combinations": len(lam), "lambda_median": float(np.median(lam)),
            "is_best_oos_sharpe_median": float(np.median(best_oos))}
