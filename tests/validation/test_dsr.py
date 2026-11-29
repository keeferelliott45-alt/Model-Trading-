import math

import numpy as np

from validation.dsr import deflated_sharpe, expected_max_sr, psr, trial_count

R = [0.01, -0.02, 0.015, 0.003, -0.007, 0.02, 0.0, -0.011, 0.008, 0.012]


def _hand(r, sr_star):
    T = len(r)
    m = sum(r) / T
    sd = math.sqrt(sum((x - m) ** 2 for x in r) / (T - 1))
    sr = m / sd
    m2 = sum((x - m) ** 2 for x in r) / T
    m3 = sum((x - m) ** 3 for x in r) / T
    m4 = sum((x - m) ** 4 for x in r) / T
    g3 = m3 / m2**1.5
    g4 = m4 / m2**2
    z = (sr - sr_star) * math.sqrt(T - 1) / math.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr**2)
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def test_psr_reference():
    assert abs(psr(R, 0.0) - _hand(R, 0.0)) < 1e-6
    assert abs(psr(R, 0.1) - _hand(R, 0.1)) < 1e-6


def test_expected_max_sr_reference():
    # N=100, var=0.01: known value ~ 0.1*(0.4228*2.3263+0.5772*2.9936... ) computed independently
    from statistics import NormalDist
    nd = NormalDist()
    g = 0.5772156649
    want = 0.1 * ((1 - g) * nd.inv_cdf(1 - 1 / 100) + g * nd.inv_cdf(1 - 1 / (100 * math.e)))
    assert abs(expected_max_sr(100, 0.01) - want) < 1e-6


def test_dsr_reference_and_monotone():
    d = deflated_sharpe(R, 50)
    sr0 = expected_max_sr(50, 1 / (len(R) - 1))
    assert abs(d["sr0"] - sr0) < 1e-12
    assert abs(d["dsr"] - _hand(R, sr0)) < 1e-6
    rng = np.random.default_rng(1)
    r = rng.normal(0.001, 0.01, 500)
    vals = [deflated_sharpe(r, n)["dsr"] for n in (1, 10, 100, 1199, 5000)]
    assert all(a > b for a, b in zip(vals, vals[1:]))
    assert abs(deflated_sharpe(r, 1)["dsr"] - psr(r, 0.0)) < 1e-12


def test_trial_count(tmp_path):
    base = ("## New trials (append below, newest last)\n| id | date | family | universe / data | configs | best | verdict | source |\n"
            "|---|---|---|---|---|---|---|---|\n")
    f = tmp_path / "log.md"
    f.write_text("| X | a | b | c | 999 | | | |\n" + base)
    assert trial_count(str(f)) == 1199
    f.write_text("| X | a | b | c | 999 | | | |\n" + base + "| N1 | 2026-12-01 | fam | u | 12 | r | v | s |\n")
    assert trial_count(str(f)) == 1211


def test_real_log():
    assert trial_count() >= 1199
