import numpy as np

from validation.bootstrap import bootstrap_report, stationary_indices


def test_deterministic():
    a = stationary_indices(200, 50, 21, seed=3)
    b = stationary_indices(200, 50, 21, seed=3)
    c = stationary_indices(200, 50, 21, seed=4)
    assert (a == b).all() and not (a == c).all()
    r = np.random.default_rng(0).normal(0.001, 0.01, 800)
    assert bootstrap_report(r, 300, seed=1) == bootstrap_report(r, 300, seed=1)


def test_mean_block_length():
    n = 2000
    idx = stationary_indices(n, 500, 21, seed=0)
    assert idx.min() >= 0 and idx.max() < n
    breaks = (idx[:, 1:] != (idx[:, :-1] + 1) % n).sum(axis=1).mean()
    mean_block = n / (1 + breaks)
    assert abs(mean_block - 21) / 21 < 0.10


def test_sharpe_median_close_to_sample():
    rng = np.random.default_rng(5)
    r = rng.normal(0.0005, 0.01, 1500)
    ppy = 365
    sr = r.mean() / r.std(ddof=1) * np.sqrt(ppy)
    se = np.sqrt((1 + 0.5 * (sr / np.sqrt(ppy)) ** 2) / len(r)) * np.sqrt(ppy)
    rep = bootstrap_report(r, 2000, seed=0, periods_per_year=ppy)
    assert abs(rep["sharpe_median"] - sr) < 2 * se
    assert rep["sharpe_p5"] < rep["sharpe_median"]
    assert 0 <= rep["p_losing_year"] <= 1 and rep["maxdd_p95"] >= rep["maxdd_median"] > 0
