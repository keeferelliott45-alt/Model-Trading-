import numpy as np
import pandas as pd

from factors import short_filter as sf


def _panel(n=60 * 24 * 8, ncoin=5, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01", periods=n, freq="h")
    cols = [f"C{i}" for i in range(ncoin)]
    QV = pd.DataFrame(rng.uniform(1, 10, (n, ncoin)) * (np.arange(ncoin) + 1), index=idx, columns=cols)
    C = pd.DataFrame(100.0, index=idx, columns=cols)
    C.iloc[: 24 * 100, 4] = np.nan  # coin 4 listed 100 days in
    return C, QV


def test_filter_never_adds_shorts_never_touches_longs_and_cap_holds():
    rng = np.random.default_rng(1)
    idx = pd.date_range("2024-01-01", periods=50, freq="D")
    W = pd.DataFrame(rng.normal(0, 0.1, (50, 6)), index=idx, columns=list("abcdef"))
    A = pd.DataFrame(rng.random((50, 6)) > 0.4, index=idx, columns=W.columns)
    F = sf.filter_shorts(W, A, cap=0.05)
    pos, neg = (W > 0).to_numpy(), (W < 0).to_numpy()
    Fv, Wv = F.to_numpy(), W.to_numpy()
    assert (Fv[pos] == Wv[pos]).all()                              # longs identical
    assert (Fv <= 0)[neg].all()                                    # shorts never flip to long
    assert (np.abs(Fv) <= np.abs(Wv) + 1e-15).all()                # never enlarges anything
    assert (Fv[neg] >= Wv[neg]).all()                              # shorts only shrink
    gross = W.abs().sum(axis=1).to_numpy()[:, None]
    assert (np.where(Fv < 0, -Fv, 0) <= 0.05 * gross + 1e-12).all()
    assert (Fv[neg & ~A.to_numpy()] == 0).all()                    # disallowed shorts removed
    assert (F.sum(axis=1) >= W.sum(axis=1) - 1e-12).all()          # no redistribution: net only rises


def test_age_and_rank_rules():
    C, QV = _panel()
    dv = sf.trailing_dollar_volume(QV)
    uni = pd.DataFrame(True, index=C.index, columns=C.columns)
    t = pd.DatetimeIndex([C.index[24 * 150], C.index[24 * 300]])
    a = sf.short_allowed(t, sf.first_bar(C), dv, uni, top_n=2)
    # coin 4 first bar is day 100; at day 150 age 50d < 180 -> not allowed even though it ranks top
    assert not a.loc[t[0], "C4"]
    assert a.loc[t[1], "C4"]                      # day 300: age 200d, highest dollar volume
    assert a.loc[t[1]].sum() == 2                 # top_n respected
    assert a.loc[t[1], "C3"] and not a.loc[t[1], "C0"]


def test_rank_is_among_universe_members_only():
    C, QV = _panel()
    dv = sf.trailing_dollar_volume(QV)
    uni = pd.DataFrame(True, index=C.index, columns=C.columns)
    uni["C4"] = False
    t = pd.DatetimeIndex([C.index[24 * 300]])
    a = sf.short_allowed(t, sf.first_bar(C), dv, uni, top_n=1)
    assert a.loc[t[0], "C3"] and a.loc[t[0]].sum() == 1


def test_uses_only_data_up_to_decision_time():
    C, QV = _panel()
    t = C.index[24 * 250]
    full = sf.short_allowed(pd.DatetimeIndex([t]), sf.first_bar(C), sf.trailing_dollar_volume(QV),
                            pd.DataFrame(True, index=C.index, columns=C.columns), top_n=3)
    Q2 = QV.copy()
    Q2.loc[Q2.index > t] = 1e12 * np.random.default_rng(3).random(Q2.loc[Q2.index > t].shape)
    C2 = C.copy()
    C2.loc[C2.index > t] = np.nan
    cut = sf.short_allowed(pd.DatetimeIndex([t]), sf.first_bar(C2), sf.trailing_dollar_volume(Q2),
                           pd.DataFrame(True, index=C.index, columns=C.columns), top_n=3)
    pd.testing.assert_frame_equal(full, cut)
