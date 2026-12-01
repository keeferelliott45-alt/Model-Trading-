"""V2-H9 tests: no look-ahead in features, monthly weights constant intra-month, Kelly bounds, online GRU uses only matured labels."""
import numpy as np
import pandas as pd

from stack.leaderboard import contestants as K, features as Fe


def _prices(n=700, seed=5, cols=("A", "B", "C")):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2019-01-01", periods=n)
    return pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.02, (n, len(cols))), axis=0)), index=idx, columns=list(cols))


def test_features_at_t_unchanged_when_future_prices_change():
    P = _prices()
    X = Fe.build_features(P)
    t = 500
    P2 = P.copy()
    P2.iloc[t + 1:] *= np.random.default_rng(1).uniform(0.4, 2.5, size=P2.iloc[t + 1:].shape)
    X2 = Fe.build_features(P2)
    assert np.allclose(X[: t + 1], X2[: t + 1], equal_nan=True)
    assert np.isfinite(X[t]).all() and X.shape[2] == 27
    P3 = P.copy()
    P3.iloc[t] *= 1.3  # the row itself does matter
    assert not np.allclose(Fe.build_features(P3)[t], X[t])
    # features need 252 rows of history
    assert np.isnan(X[:252]).all() and np.isfinite(X[300]).all()


def test_labels_use_fill_at_t_plus_1():
    P = _prices()
    avail = ~np.isnan(Fe.build_features(P)[:, :, 0])
    y = Fe.forward_labels(P, avail, 21)
    raw = (P.shift(-22) / P.shift(-1) - 1.0).to_numpy()
    t = 400
    assert np.allclose(y[t], raw[t] - raw[t].mean())
    assert np.isnan(y[-22:]).all()


def test_monthly_rebalance_holds_weights_constant_intra_month():
    P = _prices(800)
    ctx = K.make_ctx(P)
    for Wm in (K.trend_monthly(ctx), K.reversal_monthly(ctx), K.kelly_path(ctx, 1.0, 50.0)):
        W = K.daily_from_monthly(Wm, P.index)
        changed = W.ne(W.shift(1)).any(axis=1)
        changed.iloc[0] = False
        dates = W.index[changed]
        assert set(dates) <= set(Wm.index)  # weights only change on a month-end row
        for d in dates:
            assert d == P.index[P.index.to_period("M") == d.to_period("M")].max()
        for _, g in W.groupby(W.index.to_period("M")):  # constant from the first row after a month-end to the next month-end (exclusive)
            assert (g.iloc[:-1].nunique() <= 1).all()


def test_ml_weights_scale_to_10pct_vol_and_rank_demean():
    score = np.array([0.3, -0.1, 0.2, np.nan])
    vol = np.array([0.5, 0.4, 0.8, 0.5])
    w = K.scores_to_weights(score, vol)
    assert abs(w.sum()) < 1e-12 and w[3] == 0 and w[0] > w[2] > w[1]
    assert np.isclose((np.abs(w) * vol).sum(), 0.10)


def test_kelly_raw_weights_within_0_and_2_over_n():
    rng = np.random.default_rng(0)
    for k in (0.5, 1.0):
        for s in (50.0, 100.0):
            mu = rng.normal(0, 0.01, 9)
            var = rng.uniform(1e-5, 1e-3, 9)
            mu[0] = np.nan
            w = K.kelly_raw(mu, var, k, s)
            n = 8
            assert (w >= 0).all() and (w <= 2.0 / n + 1e-12).all() and w[0] == 0
            big = K.kelly_raw(np.full(9, 1.0), np.full(9, 1e-6), k, s)
            assert np.allclose(big, np.clip(1 + k, 0, 2) / 9)
            low = K.kelly_raw(np.full(9, -1.0), np.full(9, 1e-6), 1.0, s)
            assert np.allclose(low, 0.0)


def test_newly_matured_selects_only_closed_windows():
    rows = np.arange(0, 200)
    sel = Fe.newly_matured(rows, pos_prev=100, pos_cur=130)
    assert len(sel) and (sel + 22 < 130).all() and (sel + 22 >= 100).all()
    assert 130 - 22 - 1 in sel and 130 - 22 not in sel  # window ending exactly on the decision row is not yet closed before it
    assert len(Fe.newly_matured(rows, 100, 130, min_row=90)) == len(sel[sel >= 90])


def test_online_step_does_not_see_unmatured_labels():
    """Predictions at a month-end are unchanged when prices after the matured window (rows >= decision row) are altered."""
    P = _prices(620, cols=("A", "B", "C", "D"))
    ctx = K.make_ctx(P)
    t_tr = np.arange(260, 400)
    t, a = K.train_pairs(ctx, t_tr, aux=True)
    mu, sd = K._stats(ctx, t, a)
    Zt = K._seq_tensor(ctx, mu, sd)
    ystd = np.array([ctx.y21[t, a].std(), ctx.y5[t, a].std(), ctx.y10[t, a].std()])
    Y3 = np.stack([ctx.y21[t, a], ctx.y5[t, a], ctx.y10[t, a]], axis=1) / ystd
    import torch
    base = K.fit_gru(Zt, t, a, Y3, epochs=1)
    run = (420, 619)
    pr = K.gru_online_run(base, Zt, ctx, ystd, run)
    ks = sorted(pr)
    assert len(ks) >= 5
    k_cut = ks[4]  # alter everything strictly after this decision row
    P2 = P.copy()
    P2.iloc[k_cut + 1:] *= np.random.default_rng(2).uniform(0.5, 2.0, size=P2.iloc[k_cut + 1:].shape)
    ctx2 = K.make_ctx(P2)
    Zt2 = K._seq_tensor(ctx2, mu, sd)  # same standardisation stats, as in the real run
    pr2 = K.gru_online_run(base, Zt2, ctx2, ystd, run)
    for m in ks:
        if m <= k_cut:
            assert np.allclose(pr[m], pr2[m], equal_nan=True, atol=1e-6), m
    assert any(not np.allclose(pr[m], pr2[m], equal_nan=True, atol=1e-6) for m in ks if m > k_cut)
    # and the online model actually moved away from the base model
    base_pred = K._predict_rows(base, Zt, ctx, ks[-1])
    assert not np.allclose(base_pred, pr[ks[-1]], atol=1e-7)
    _ = torch


def test_reversal_brake_halves_gross_after_drawdown():
    P = _prices(800)
    ctx = K.make_ctx(P)
    W0 = K.reversal_monthly(ctx, brake_dd=10.0)  # brake never triggers
    W1 = K.reversal_monthly(ctx, brake_dd=-1.0)  # brake always triggers (dd < +1)
    g0, g1 = W0.abs().sum(axis=1), W1.abs().sum(axis=1)
    assert np.allclose(g1[g0 > 0], 0.5 * g0[g0 > 0])
