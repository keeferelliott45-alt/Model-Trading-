"""Hansen (2005) SPA test. Studentised by bootstrap std of sqrt(n)*mean(d) (no Newey-West); positive d = strategy beats benchmark; stat floored at 0; p = P(T* >= T) so an all-poor set gives p=1; lower mu=min(dbar,0), upper mu=0."""
from __future__ import annotations

import numpy as np
import pandas as pd

from validation.bootstrap import stationary_indices


def benchmark_btc(btc_returns):
    return btc_returns


def benchmark_60_40(btc, gld):
    return 0.6 * btc + 0.4 * gld


def spa_test(strategy_returns, benchmark_returns, n_boot=10_000, mean_block=21, seed=0, chunk=250) -> dict:
    S = strategy_returns.to_frame() if isinstance(strategy_returns, pd.Series) else strategy_returns
    D = S.sub(benchmark_returns, axis=0).dropna().to_numpy(float)
    n, K = D.shape
    dbar = D.mean(axis=0)
    boot = np.empty((n_boot, K))
    done = 0
    while done < n_boot:
        m = min(chunk, n_boot - done)
        idx = stationary_indices(n, m, mean_block, seed=seed * 1_000_003 + done)
        boot[done:done + m] = D[idx].mean(axis=1)
        done += m
    omega = np.sqrt(n) * boot.std(axis=0, ddof=1)
    omega = np.maximum(omega, 1e-300)
    stat = max(float((np.sqrt(n) * dbar / omega).max()), 0.0)
    thresh = np.sqrt(2 * np.log(np.log(n)))
    g = {
        "consistent": np.where(np.sqrt(n) * dbar / omega <= -thresh, dbar, 0.0),
        "lower": np.minimum(dbar, 0.0),
        "upper": np.zeros(K),
    }
    out = {"stat": stat}
    for name, mu in g.items():
        Z = np.sqrt(n) * (boot - dbar + mu) / omega  # recentre bootstrap mean at mu
        Tb = np.maximum(Z.max(axis=1), 0.0)
        out["p_" + name] = float((Tb >= stat).mean())
    return {"p_consistent": out["p_consistent"], "p_lower": out["p_lower"], "p_upper": out["p_upper"], "stat": out["stat"]}
