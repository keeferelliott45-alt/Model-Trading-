import numpy as np
import pandas as pd

from validation.pbo import pbo

SEEDS = range(20)  # single-sample PBO is seed-dispersed; gate on the 20-seed mean (D-023)


def _mean_pbo(edge):
    vals = []
    for sd in SEEDS:
        X = np.random.default_rng(sd).normal(0, 0.01, (1600, 10))
        if edge:
            X[:, 0] += 0.1 * 0.01
        vals.append(pbo(pd.DataFrame(X))["pbo"])
    return float(np.mean(vals)), vals


def test_noise_pbo_mean_near_half():
    m, _ = _mean_pbo(False)
    assert 0.40 <= m <= 0.60


def test_planted_edge_mean_pbo_low():
    m, _ = _mean_pbo(True)
    assert m < 0.10


def test_n_combinations():
    X = np.random.default_rng(0).normal(0, 0.01, (320, 4))
    assert pbo(pd.DataFrame(X))["n_combinations"] == 12870
