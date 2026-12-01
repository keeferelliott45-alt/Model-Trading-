import numpy as np
import pandas as pd

from stack import sizing as z


def _R(n=700, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=n)
    return pd.DataFrame({"B": rng.normal(0.0008, 0.006, n), "D": rng.normal(0.0004, 0.02, n)}, index=idx)


def test_multiplier_bounds_and_start():
    R = _R()
    for k in (0.5, 1.0, 5.0):
        for s in (50.0, 100.0, 0.001):
            m = z.sleeve_multiplier(R["B"] * 3, k, s)
            assert (m >= 0).all() and (m <= 2).all()
    assert z.sleeve_multiplier(R["B"], 1.0, 50.0).iloc[0] == 1.0


def test_smoothing_recursion():
    R = _R()
    k, s = 1.0, 50.0
    m = z.sleeve_multiplier(R["B"], k, s)
    mu = R["B"].rolling(252, min_periods=126).mean().shift(2)
    var = R["B"].rolling(63, min_periods=63).var().shift(2)
    raw = (1 + k * np.tanh(mu / (var * s))).clip(0, 2).fillna(1.0)
    i = 400
    assert np.isclose(m.iloc[i], 0.75 * raw.iloc[i] + 0.25 * m.iloc[i - 1])


def test_k_zero_is_plain():
    R = _R()
    assert (z.sleeve_multiplier(R["B"], 0.0, 50.0) == 1.0).all()


def test_no_lookahead_in_mu_sigma():
    R = _R()
    t = 500
    R2 = R.copy()
    R2.iloc[t - z.LAG + 1:] *= 7.0  # corrupt everything not yet realised at row t
    a, b = z.combine(R, 1.0, 50.0), z.combine(R2, 1.0, 50.0)
    for key in ("mult", "w"):
        pd.testing.assert_frame_equal(a[key].iloc[: t + 1], b[key].iloc[: t + 1])
    pd.testing.assert_series_equal(a["scale"].iloc[: t + 1], b["scale"].iloc[: t + 1])


def test_vol_target_roughly_met_and_plain_is_k_none():
    R = _R(1500)
    p = z.combine(R)
    assert (p["mult"] == 1.0).all().all()
    v = p["net"].dropna().iloc[200:]
    assert 0.07 < v.std() * np.sqrt(252) < 0.14


def test_ks_chosen_on_train_only():
    R = _R(800)
    nets = {ks: z.combine(R, *ks)["net"] for ks in z.COMBOS}
    train = np.arange(0, 400)
    test = np.arange(400, 800)
    c1 = z.choose_ks(nets, train)
    nets2 = {ks: n.copy() for ks, n in nets.items()}
    for n in nets2.values():
        n.iloc[test] = np.random.default_rng(9).normal(0, 1, len(test))  # change only test rows
    assert z.choose_ks(nets2, train) == c1
    assert c1 in z.COMBOS
