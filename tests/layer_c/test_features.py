import numpy as np
import pandas as pd

from xsection.layer_c.features import ALL_FEATURES, BASE_FEATURES, build_features, feature_names

PREREG_BASE = ["r1", "r2", "r3", "r6", "r12", "r24", "r48", "r96", "r168", "vol24", "vol168", "volratio", "range24",
               "dvolz168", "volchg6_48", "amihud24", "fund_level", "fund_chg24", "beta336"]


def _panel(n=700, k=8, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01", periods=n, freq="h", name="t")
    cols = [f"C{i}" for i in range(k)]
    C = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (n, k)), axis=0)), index=idx, columns=cols)
    H = C * (1 + rng.uniform(0, 0.01, (n, k)))
    L = C * (1 - rng.uniform(0, 0.01, (n, k)))
    QV = pd.DataFrame(rng.uniform(1e5, 1e6, (n, k)), index=idx, columns=cols)
    F = pd.DataFrame(rng.normal(0, 1e-4, (n, k)), index=idx, columns=cols)
    F.iloc[:, 0] = np.nan
    uni = pd.DataFrame(True, index=idx, columns=cols)
    return C, H, L, QV, F, uni


def test_feature_names_match_prereg():
    assert BASE_FEATURES == PREREG_BASE
    exp = PREREG_BASE + [f"{b}_{s}" for b in PREREG_BASE for s in ("xsmean", "xsdev")] + ["hour_sin", "hour_cos"]
    assert feature_names() == exp == ALL_FEATURES
    assert len(set(exp)) == 59


def test_build_shape_and_xs_properties():
    C, H, L, QV, F, uni = _panel()
    X = build_features(C, H, L, QV, F, uni)
    assert list(X.columns) == ALL_FEATURES
    assert X.index.names == ["t", "coin"]
    g = X.groupby(level="t")
    # deviation from the mean averages to zero; xsmean constant within t
    assert np.allclose(g["r24_xsdev"].mean().dropna(), 0, atol=1e-5)
    assert (g["r24_xsmean"].std().dropna() < 1e-6).all()
    assert X["fund_level"].xs("C0", level="coin").isna().all()


def test_no_feature_changes_when_future_bars_change():
    C, H, L, QV, F, uni = _panel()
    X = build_features(C, H, L, QV, F, uni)
    t0 = C.index[450]
    C2, H2, L2, QV2, F2 = (x.copy() for x in (C, H, L, QV, F))
    for x in (C2, H2, L2, QV2):
        x.loc[x.index > t0] *= 7.3
    F2.loc[F2.index > t0] += 0.01
    X2 = build_features(C2, H2, L2, QV2, F2, uni)
    a = X[X.index.get_level_values("t") <= t0]
    b = X2[X2.index.get_level_values("t") <= t0]
    pd.testing.assert_frame_equal(a, b)
    # sanity: features after t0 do change
    assert not X.loc[X.index.get_level_values("t") > t0 + pd.Timedelta(hours=5)].equals(
        X2.loc[X2.index.get_level_values("t") > t0 + pd.Timedelta(hours=5)])
