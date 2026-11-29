"""Stationary bootstrap (Politis & Romano 1994). Max drawdown reported as a positive magnitude on compounded equity; chunks for losing-year use floor(n/ppy) blocks."""
from __future__ import annotations

import numpy as np
import pandas as pd


def stationary_indices(n, n_paths, mean_block=21, seed=0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    restart = rng.random((n_paths, n)) < 1.0 / mean_block
    restart[:, 0] = True
    starts = rng.integers(0, n, (n_paths, n), dtype=np.int32)
    t = np.arange(n, dtype=np.int32)
    last = np.maximum.accumulate(np.where(restart, t, 0), axis=1)  # position of the latest block start
    base = np.take_along_axis(starts, last, axis=1)
    return ((base + t - last) % n).astype(np.int32)


def _max_dd(paths):
    eq = np.cumprod(1.0 + paths, axis=1)
    peak = np.maximum.accumulate(np.concatenate([np.ones((eq.shape[0], 1)), eq], axis=1), axis=1)[:, 1:]
    return (1.0 - eq / peak).max(axis=1)


def bootstrap_report(returns, n_paths=10_000, mean_block=21, periods_per_year=365, seed=0, chunk=1000) -> dict:
    r = np.asarray(returns, float)
    r = r[~np.isnan(r)]
    n = len(r)
    sharpes, dds, losing = [], [], []
    n_chunks = n // periods_per_year
    done = 0
    while done < n_paths:
        m = min(chunk, n_paths - done)
        idx = stationary_indices(n, m, mean_block, seed=seed * 1_000_003 + done)
        paths = r[idx]
        sd = paths.std(axis=1, ddof=1)
        sharpes.append(paths.mean(axis=1) / sd * np.sqrt(periods_per_year))
        dds.append(_max_dd(paths))
        if n_chunks > 0:
            blocks = paths[:, : n_chunks * periods_per_year].reshape(m, n_chunks, periods_per_year)
            comp = np.prod(1.0 + blocks, axis=2) - 1.0
            losing.append((comp < 0).mean(axis=1))
        done += m
    sh = np.concatenate(sharpes)
    dd = np.concatenate(dds)
    return {
        "sharpe_p5": float(np.percentile(sh, 5)),
        "sharpe_median": float(np.median(sh)),
        "maxdd_median": float(np.median(dd)),
        "maxdd_p95": float(np.percentile(dd, 95)),
        "p_losing_year": float(np.concatenate(losing).mean()) if losing else float("nan"),
        "n_paths": int(n_paths),
    }
