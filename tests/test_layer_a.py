"""T4.1 tests: filtered HMM probabilities have no look-ahead; risk-on labelling uses training rows only; schema passes. Offline/synthetic."""
import numpy as np
import pandas as pd

from regime import adapter, models as M


def _data(n=400, seed=1):
    rng = np.random.default_rng(seed)
    state = (np.arange(n) // 80) % 2
    X = rng.normal(size=(n, 8)) + state[:, None] * 1.5
    nr = np.where(state == 1, 0.002, -0.002) + rng.normal(0, 0.005, n)
    return X, nr


def test_filtered_probability_has_no_lookahead():
    X, nr = _data()
    train = np.arange(0, 300)
    p_full = M.fit_hmm_p(X, nr, train, 2)
    # alter every row after t; the model fit uses train rows only (all <= 299), so p_t for t<=T0 must be bit-identical
    T0 = 320
    X2 = X.copy()
    X2[T0 + 1:] = np.random.default_rng(9).normal(size=X2[T0 + 1:].shape) * 5 + 3
    p_alt = M.fit_hmm_p(X2, nr, train, 2)
    assert np.allclose(p_full[:T0 + 1], p_alt[:T0 + 1], atol=1e-12)
    assert not np.allclose(p_full[T0 + 1:], p_alt[T0 + 1:])


def test_forward_filter_is_causal_on_raw_recursion():
    rng = np.random.default_rng(0)
    K = 3
    A = rng.dirichlet(np.ones(K), size=K)
    pi = rng.dirichlet(np.ones(K))
    lb = rng.normal(size=(200, K))
    a = M.forward_filter(pi, A, lb)
    lb2 = lb.copy()
    lb2[120:] += 7.0
    b = M.forward_filter(pi, A, lb2)
    assert np.allclose(a[:120], b[:120])
    assert np.allclose(a.sum(axis=1), 1.0)


def test_risk_on_state_uses_training_rows_only():
    T = 200
    filt = np.zeros((T, 2))
    filt[:, 0] = 1.0                      # state 0 on all rows ...
    filt[100:, :] = [0.0, 1.0]            # ... state 1 from row 100
    nr = np.where(np.arange(T) < 100, 0.01, -0.01).astype(float)  # train part (rows <100): state 0 is better
    nr_test_poison = nr.copy()
    nr_test_poison[100:] = 5.0            # a huge return in the (non-training) test rows must be ignored
    train = np.arange(0, 100)
    assert M.risk_on_state(filt, nr, train) == M.risk_on_state(filt, nr_test_poison, train)
    assert M.risk_on_state(filt, nr_test_poison, train) == 0
    # sanity: using the poisoned test rows would flip it
    assert M.risk_on_state(filt, nr_test_poison, np.arange(0, 200)) == 1


def test_logistic_uses_training_rows_only():
    X, _ = _data()
    lab = (np.arange(len(X)) // 80 % 2 == 1).astype(float)
    train = np.arange(0, 300)
    p1 = M.fit_logit_p(X, lab, train)
    lab2 = lab.copy()
    lab2[300:] = 1 - lab2[300:]
    p2 = M.fit_logit_p(X, lab2, train)
    assert np.allclose(p1, p2)


def test_adapter_schema():
    p = pd.Series(np.linspace(0, 1, 30), index=pd.bdate_range("2023-01-02", periods=30))
    df = adapter.to_signals(p)
    assert list(df.columns) == ["timestamp", "asset", "signal", "confidence"]
    assert (df.asset == "RISK_ON").all() and str(df.timestamp.dt.tz) == "UTC"
    assert np.allclose(df.signal, p.to_numpy() - 0.5) and np.allclose(df.confidence, np.abs(p.to_numpy() - 0.5) * 2)


def test_prereg_label_is_equal_weight_over_all_11_assets():
    from connectors import layerab as L
    from regime import evaluate as E
    idx = pd.bdate_range("2024-01-01", periods=60)
    rng = np.random.default_rng(0)
    r = pd.DataFrame(rng.normal(0, 0.01, (60, 11)), index=idx, columns=L.BASKET11)
    r.loc[idx[:30], "CRWV"] = np.nan  # asset not yet listed: excluded until it exists
    C = (1 + r.fillna(0)).cumprod()
    C.loc[idx[:30], "CRWV"] = np.nan
    lab = E.prereg_label(C)
    rr = C.pct_change()
    eq = rr.mean(axis=1)  # equal weight over the 11 (available) assets, incl. GLD and SLV
    t = 35
    fwd = (1 + eq.iloc[t + 1:t + 21]).prod() - 1
    assert lab.iloc[t] == float(fwd > 0)
    assert lab.iloc[-20:].isna().all()
    assert "GLD" in L.BASKET11 and "SLV" in L.BASKET11 and len(L.BASKET11) == 11
