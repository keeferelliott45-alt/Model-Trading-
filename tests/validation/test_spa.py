import numpy as np
import pandas as pd

from validation.spa import benchmark_60_40, benchmark_btc, spa_test


def _data(seed, alpha, T=1500, K=5):
    rng = np.random.default_rng(seed)
    b = pd.Series(rng.normal(0, 0.01, T))
    S = pd.DataFrame(rng.normal(0, 0.01, (T, K)))
    S[0] += alpha * 0.01
    return S, b


def test_noise_not_rejected():
    S, b = _data(0, 0.0)
    r = spa_test(S, b, n_boot=2000, seed=0)
    assert r["p_consistent"] > 0.1
    assert r["p_lower"] <= r["p_consistent"] <= r["p_upper"] + 1e-12


def test_planted_alpha_rejected():
    S, b = _data(1, 0.1)
    r = spa_test(S, b, n_boot=2000, seed=0)
    assert r["p_consistent"] < 0.05


def test_series_input_and_determinism():
    S, b = _data(2, 0.1)
    a = spa_test(S[0], b, n_boot=500, seed=3)
    c = spa_test(S[0], b, n_boot=500, seed=3)
    assert a == c


def test_benchmarks():
    btc = pd.Series([0.01, -0.02, 0.03]); gld = pd.Series([0.0, 0.01, -0.01])
    assert benchmark_btc(btc) is btc
    assert np.allclose(benchmark_60_40(btc, gld), [0.006, -0.008, 0.014])


def test_poor_strategy_not_rejected():
    S, b = _data(3, -0.5)
    r = spa_test(S, b, n_boot=1000, seed=0)
    assert r["stat"] == 0.0 and r["p_consistent"] > 0.9
    assert r["p_lower"] <= r["p_consistent"] <= r["p_upper"] + 1e-12
