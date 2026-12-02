"""V3-H11: trend/quant_v3.py (veto, residual prices, equality with Layer B when no veto)."""
import numpy as np
import pandas as pd

from trend import layer_b as B
from trend import quant_v3 as Q


def _prices(T=900, cols=("BTC", "ETH", "AMD", "GLD"), seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2018-01-01", periods=T)
    r = rng.normal(0.0004, 0.012, (T, len(cols)))
    P = pd.DataFrame(100 * np.exp(np.cumsum(r, axis=0)), index=idx, columns=list(cols))
    return P


def test_no_veto_equals_layer_b():
    P = _prices()
    W0, _, _ = B.basket_weights(P)
    W1, st = Q.quant_weights(P, P)
    assert np.allclose(W0.to_numpy(), W1.to_numpy())
    vl = pd.DataFrame(False, index=P.index, columns=P.columns)
    W2, _ = Q.quant_weights(P, P, vl, vl.copy())
    assert np.allclose(W0.to_numpy(), W2.to_numpy())


def test_veto_blocks_new_longs_but_keeps_held_and_flags_nan_off():
    P = _prices()
    W0, _, _ = B.basket_weights(P)
    vl = pd.DataFrame(True, index=P.index, columns=P.columns)       # veto every new long everywhere, always
    vs = pd.DataFrame(False, index=P.index, columns=P.columns)
    W, st = Q.quant_weights(P, P, vl, vs)
    assert (W.clip(lower=0).sum(axis=1) == 0).all()                  # starting flat, no long can ever be opened
    assert (W <= 1e-12).all().all()
    assert st["veto_binding"].sum() > 0
    # veto only from the middle: longs opened before may persist (never forced out by the veto), nothing new is added after it
    vl2 = vl.copy()
    vl2.iloc[:500] = False
    W2, _ = Q.quant_weights(P, P, vl2, vs)
    late = W2.iloc[600:]
    early_long = W2.iloc[499].clip(lower=0)
    assert (late.clip(lower=0) <= early_long.to_numpy() + 1e-12).all().all()


def test_veto_blocks_new_shorts():
    P = _prices()
    vs = pd.DataFrame(True, index=P.index, columns=P.columns)
    vl = pd.DataFrame(False, index=P.index, columns=P.columns)
    W, _ = Q.quant_weights(P, P, vl, vs)
    assert (W >= -1e-12).all().all()


def test_veto_flags_nan_is_off_and_assets_map():
    Z = pd.DataFrame({"GLD": [3.0, np.nan, 1.0], "AMD": [3.0, 3.0, np.nan], "BTC": [2.5, 0, 0], "CEG": [np.nan] * 3}, index=pd.bdate_range("2024-01-01", periods=3))
    vl, vs = Q.veto_flags(Z, ["GLD", "AMD", "BTC", "CEG"])
    assert list(vl["GLD"]) == [True, False, False] and list(vl["BTC"]) == [True, False, False]
    assert not vl["AMD"].any() and list(vs["AMD"]) == [True, True, False] and not vs["CEG"].any() and not vs["GLD"].any()


def test_rolling_betas_match_ols_and_use_only_past():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2020-01-01", periods=400)
    x = pd.DataFrame(rng.normal(0, 0.01, (400, 2)), index=idx, columns=["p1", "p2"])
    y = 0.8 * x["p1"] - 0.3 * x["p2"] + rng.normal(0, 0.005, 400)
    b = Q.rolling_betas(y, x, 252)
    t = 350
    X = np.c_[x.iloc[t - 251:t + 1].to_numpy()]
    X1 = X - X.mean(0)
    ref = np.linalg.lstsq(X1, y.iloc[t - 251:t + 1].to_numpy() - y.iloc[t - 251:t + 1].mean(), rcond=None)[0]
    assert np.allclose(b.iloc[t].to_numpy(), ref, atol=1e-8) and b.iloc[:251].isna().all().all()
    b1 = Q.rolling_betas(y, x[["p1"]], 252)
    ref1 = np.polyfit(x["p1"].iloc[t - 251:t + 1], y.iloc[t - 251:t + 1], 1)[0]
    assert np.isclose(b1.iloc[t, 0], ref1)
    y2 = y.copy()
    y2.iloc[360:] += 5.0                                             # change after t
    assert np.allclose(Q.rolling_betas(y2, x, 252).iloc[:360].dropna().to_numpy(), b.iloc[:360].dropna().to_numpy())


def test_residual_prices_causal_and_raw_names_unchanged():
    P = _prices(cols=("BTC", "ETH", "AMD", "GLD"))
    rng = np.random.default_rng(5)
    prox = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (len(P), 2)), axis=0)), index=P.index, columns=["SMH", "XLU"])
    R = Q.residual_prices(P, prox)
    assert (R["BTC"] == P["BTC"]).all() and (R["GLD"] == P["GLD"]).all()
    assert R["ETH"].iloc[:252].isna().all() and R["ETH"].iloc[300:].notna().all()
    P2, prox2 = P.copy(), prox.copy()
    P2.iloc[700:] *= 2.0
    prox2.iloc[700:] *= 0.5
    R2 = Q.residual_prices(P2, prox2)
    assert np.allclose(R["AMD"].iloc[:700].dropna().to_numpy(), R2["AMD"].iloc[:700].dropna().to_numpy())
    assert np.allclose(R["ETH"].iloc[:700].dropna().to_numpy(), R2["ETH"].iloc[:700].dropna().to_numpy())
