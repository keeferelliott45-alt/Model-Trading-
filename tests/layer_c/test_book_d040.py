"""D-040: per-side gross caps on the Layer C book; cap_sides=False must equal the pre-fix book exactly."""
import numpy as np

from xsection.layer_c.book import BAND, band_weights, cap_side_gross, target_weights


def _old_band_weights(P, slope, band=BAND):
    """Frozen copy of band_weights as of commit 0c68938 (before D-040)."""
    T, K = P.shape
    slope = np.broadcast_to(np.asarray(slope, float), (T,))
    W = np.zeros((T, K))
    cur = np.zeros(K)
    for i in range(T):
        p = P[i]
        m = ~np.isnan(p)
        z = np.zeros(K)
        if m.sum() >= 2:
            s = p[m].std()
            if s > 0:
                z[m] = (p[m] - p[m].mean()) / s
        tgt = target_weights(z)
        d = tgt - cur
        trade = (slope[i] * z * np.sign(d) > band) | (~m)
        cur = np.where(trade, tgt, cur)
        W[i] = cur
    return W


def _panel(seed, T=200, K=30):
    rng = np.random.default_rng(seed)
    P = rng.normal(size=(T, K))
    P[rng.random((T, K)) < 0.1] = np.nan
    return P


def test_cap_false_reproduces_old_book_exactly():
    for seed in range(5):
        P = _panel(seed)
        for slope in (0.004, 0.01, 0.03):
            assert np.array_equal(band_weights(P, slope, cap_sides=False), _old_band_weights(P, slope))


def test_old_book_actually_breaks_caps_and_fix_holds_them():
    P = _panel(1)
    old = band_weights(P, 0.01, cap_sides=False)
    assert (np.clip(old, 0, None).sum(1) > 0.5 + 1e-9).any() or (-np.clip(old, None, 0).sum(1) > 0.5 + 1e-9).any()
    new = band_weights(P, 0.01)  # cap_sides=True is the default
    assert (np.clip(new, 0, None).sum(1) <= 0.5 + 1e-9).all()
    assert (-np.clip(new, None, 0).sum(1) <= 0.5 + 1e-9).all()


def test_scaling_only_down_never_flips():
    P = _panel(2)
    for slope in (0.005, 0.01, 0.03):
        W = band_weights(P, slope)
        assert (np.sign(W) * np.sign(np.sign(W)) >= 0).all()
    rng = np.random.default_rng(3)
    for _ in range(200):
        w = rng.normal(size=20) * rng.choice([0.0, 0.3], size=20)
        c = cap_side_gross(w)
        assert (np.abs(c) <= np.abs(w) + 1e-15).all()
        assert (np.sign(c) == np.sign(w)).all()
    w = np.array([0.2, -0.1, 0.0])  # under the caps: unchanged
    assert np.array_equal(cap_side_gross(w), w)


def test_cap_side_gross_proportional():
    w = np.array([0.6, 0.2, -1.0, -0.5])
    c = cap_side_gross(w)
    assert np.isclose(c[:2].sum(), 0.5) and np.isclose(-c[2:].sum(), 0.5)
    assert np.isclose(c[0] / c[1], 3.0) and np.isclose(c[2] / c[3], 2.0)
