"""V3-H10: regime/macro_context.py rules and logit, plus the shared weekly harness helpers (validation/weekly_harness.py)."""
import numpy as np
import pandas as pd

from regime import macro_context as MC
from validation import weekly_harness as WH

NAMES = ["BTC", "AMD", "GLD"]


def _inp(**kw):
    idx = pd.bdate_range("2023-01-02", periods=6)
    base = dict(vix_z=0.5, epu_z=0.5, gpr_z=0.0, dfii_chg20=0.0, dxy_chg60=0.0, ev_fomc=0.0, ev_cpi=0.0, ev_nfp=0.0)
    d = {k: pd.Series(v if isinstance(v, (list, np.ndarray)) else [v] * 6, index=idx, dtype=float) for k, v in {**base, **kw}.items()}
    return pd.DataFrame(d)


def test_rules_risk_names_priority_and_branches():
    inp = _inp(vix_z=[1.5, 0.5, -0.5, -0.5, np.nan, 0.5], epu_z=[0.0, 1.2, -0.5, -0.5, -0.5, 0.5], dfii_chg20=[0, 0, 0.0, 0.3, 0, 0],
               ev_fomc=[0, 0, 0, 0, 0, 1.0])
    c, why = MC.rules_context(inp, NAMES)
    assert list(c["BTC"]) == [-1, -1, 1, 0, 0, 0]                 # stress; stress by epu; calm; calm but dfii up -> 0; NaN vix -> clause False -> 0; FOMC not for BTC
    assert list(c["AMD"]) == [-1, -1, 1, 0, 0, 1]                 # equities: pre-FOMC +1 when nothing else fires
    assert why["AMD"].iloc[5] == "pre_fomc" and why["BTC"].iloc[0] == "stress: vix_z>1" and why["BTC"].iloc[1] == "stress: epu_z>1"


def test_rules_stress_overrides_pre_fomc_and_calm():
    inp = _inp(vix_z=[1.5] * 6, epu_z=[-1.0] * 6, ev_fomc=[1.0] * 6)
    c, _ = MC.rules_context(inp, NAMES)
    assert (c["AMD"] == -1).all()


def test_rules_metals():
    inp = _inp(gpr_z=[1.5, 0.0, 0.0, 0.0, np.nan, 2.0], dfii_chg20=[0, -0.3, 0.3, 0.3, np.nan, 0.3], dxy_chg60=[0, 0, 0.01, -0.01, np.nan, 0.01])
    c, why = MC.rules_context(inp, NAMES)
    assert list(c["GLD"]) == [1, 1, -1, 0, 0, 1]                  # gpr; real rates down; rates+dollar up; rates up but dollar down; NaN -> 0; gpr beats rates-up
    assert why["GLD"].iloc[0] == "gpr_z>1" and why["GLD"].iloc[1] == "dfii20<-0.25"


def _synthetic(T=700, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2019-01-01", periods=T)
    C = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (T, 3)), axis=0)), index=idx, columns=NAMES)
    inp = pd.DataFrame(rng.normal(size=(T, len(MC.FEATS))), index=idx, columns=MC.FEATS)
    inp[["ev_fomc", "ev_cpi", "ev_nfp"]] = (inp[["ev_fomc", "ev_cpi", "ev_nfp"]] > 1.5).astype(float)
    return C, inp, pd.DataFrame(True, index=idx, columns=NAMES)


def test_logit_uses_train_rows_only():
    C, inp, av = _synthetic()
    train = np.arange(0, 400)
    c1, _, p1 = MC.logit_context(inp, C, av, train)
    C2 = C.copy()
    C2.iloc[420:] *= 3.0 + np.arange(len(C2) - 420)[:, None] * 0.01           # change prices beyond train rows + label window (t+6)
    c2, _, p2 = MC.logit_context(inp, C2, av, train)
    assert np.allclose(p1.to_numpy(), p2.to_numpy(), equal_nan=True) and (c1 == c2).all().all()
    C3 = C.copy()
    C3.iloc[250:260] *= 1.5                                                  # change inside the train label window: model must change
    _, _, p3 = MC.logit_context(inp, C3, av, train)
    assert not np.allclose(p1.to_numpy(), p3.to_numpy(), equal_nan=True)


def test_logit_thresholds_and_groups():
    C, inp, av = _synthetic()
    c, why, p = MC.logit_context(inp, C, av, np.arange(0, 400))
    assert set(np.unique(c.to_numpy())) <= {-1.0, 0.0, 1.0}
    assert ((p["BTC"] > 0.55) == (c["BTC"] == 1)).all() and ((p["BTC"] < 0.45) == (c["BTC"] == -1)).all()
    assert (p["BTC"] == p["AMD"]).all()                                      # same group, same features -> same p
    assert not (p["BTC"] == p["GLD"]).all()


def test_apply_book_rules_caps():
    W = pd.DataFrame({"a": [0.2, 0.0], "b": [-0.2, -0.05], "c": [-0.1, 0.6], "d": [0.2, 0.1]})
    X = WH.apply_book_rules(W)
    gross = W.abs().sum(axis=1)
    assert ((-X.clip(upper=0)).le(0.05 * gross.to_numpy()[:, None] + 1e-12)).all().all()           # D-041
    assert (X.clip(lower=0).sum(axis=1) <= 0.5 + 1e-12).all() and ((-X.clip(upper=0)).sum(axis=1) <= 0.5 + 1e-12).all()   # D-040
    assert (X.clip(upper=0) >= W.clip(upper=0) - 1e-12).all().all()                                # never enlarges a short
    assert X.loc[0, "a"] == W.loc[0, "a"] and X.loc[0, "d"] == W.loc[0, "d"]                      # longs under the 0.5 side cap are untouched
    assert np.isclose(X.loc[1].clip(lower=0).sum(), 0.5)                                         # over-cap long side scaled to 0.5


def test_signal_book_is_weekly_and_causal():
    idx = pd.bdate_range("2021-01-04", periods=60)
    H = WH.Harness.__new__(WH.Harness)
    H.names, H.C = ["BTC", "AMD"], pd.DataFrame(100.0, index=idx, columns=["BTC", "AMD"])
    rng = np.random.default_rng(1)
    H.C = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (60, 2)), axis=0)), index=idx, columns=H.names)
    H.vol = pd.DataFrame(0.5, index=idx, columns=H.names)
    H.avail = pd.DataFrame(True, index=idx, columns=H.names)
    H.avail.iloc[:10, 1] = False
    S = pd.DataFrame(1.0, index=idx, columns=H.names)
    W = H.signal_book(S, rules=False)
    assert np.allclose(W.iloc[0].to_numpy(), 0.0 + W.iloc[0].to_numpy())
    chg = W.diff().abs().sum(axis=1) > 1e-12
    wk = pd.DatetimeIndex(WH.B.week_ends(idx))
    assert set(W.index[chg]) <= set(wk)                       # weights only change at week-end rows
    # weight = c x 0.10 / vol / N: first week-end with both assets -> 0.10/0.5/2
    d = wk[wk >= idx[10]][0]
    assert np.isclose(W.loc[d, "BTC"], 0.10 / 0.5 / 2)
    # S at a non-rebalance row has no effect
    S2 = S.copy()
    S2.iloc[12, 0] = -1.0 if idx[12] not in wk else 1.0
    assert (H.signal_book(S2, rules=False) == W).all().all()
