"""V2-H3 tests: on-chain inputs have no look-ahead and a 1-business-day lag; the v1 Layer A path is unchanged. Offline/synthetic."""
import inspect

import numpy as np
import pandas as pd

from connectors import layerab as L
from regime import evaluate as E
from regime import inputs as RI

DAYS = pd.date_range("2020-01-01", periods=900, freq="D")  # CoinMetrics is a calendar-day series
BDAYS = pd.bdate_range("2020-06-01", periods=500)


def _raw(seed=0):
    rng = np.random.default_rng(seed)
    fin = pd.Series(rng.gamma(5, 10_000, len(DAYS)), index=DAYS)
    fout = pd.Series(rng.gamma(5, 10_000, len(DAYS)), index=DAYS)
    mv = pd.Series(1.5 + np.cumsum(rng.normal(0, 0.01, len(DAYS))), index=DAYS)
    return fin, fout, mv


def test_onchain_columns_and_no_lookahead():
    fin, fout, mv = _raw()
    base = RI.build_onchain_inputs(fin, fout, mv, BDAYS)
    assert list(base.columns) == ["btc_netflow_z7", "btc_mvrv_z"]
    T0 = BDAYS[300]
    fin2, fout2, mv2 = fin.copy(), fout.copy(), mv.copy()
    for s in (fin2, fout2, mv2):  # wreck every observation dated >= T0
        s[s.index >= T0] = s[s.index >= T0] * 7.0 + 123.0
    alt = RI.build_onchain_inputs(fin2, fout2, mv2, BDAYS)
    assert base.loc[:T0].equals(alt.loc[:T0])          # rows up to and including T0 do not see obs dated >= T0
    assert not base.loc[BDAYS[301]:].equals(alt.loc[BDAYS[301]:])


def test_one_business_day_lag():
    fin, fout, mv = _raw(1)
    d = pd.Timestamp("2021-03-10")                      # a Wednesday
    assert d.weekday() == 2
    mv2 = mv.copy()
    mv2[d] += 5.0                                       # single-day spike in MVRV observed on d
    a = RI.build_onchain_inputs(fin, fout, mv, BDAYS)["btc_mvrv_z"]
    b = RI.build_onchain_inputs(fin, fout, mv2, BDAYS)["btc_mvrv_z"]
    assert a.loc[d] == b.loc[d]                         # not usable on its own observation day
    assert a.loc[d + pd.offsets.BDay(1)] != b.loc[d + pd.offsets.BDay(1)]  # usable one business day later
    # a Sunday observation (complete at 24:00 UTC Sunday) becomes usable on Monday and is invisible on the preceding Friday row
    sun = pd.Timestamp("2021-03-14")
    assert sun.weekday() == 6
    mv3 = mv.copy()
    mv3[sun] += 5.0
    c = RI.build_onchain_inputs(fin, fout, mv3, BDAYS)["btc_mvrv_z"]
    mon, fri = pd.Timestamp("2021-03-15"), pd.Timestamp("2021-03-12")
    assert c.loc[fri] == a.loc[fri] and c.loc[mon] != a.loc[mon]


def test_netflow_is_trailing_7d_inflow_minus_outflow():
    fin, fout, mv = _raw(2)
    net7 = (fin - fout).rolling(7).sum()
    x = RI.build_onchain_inputs(fin, fout, mv, BDAYS)["btc_netflow_z7"]
    lagged = net7.copy()
    lagged.index = lagged.index + pd.offsets.BDay(1)
    lagged = lagged[~lagged.index.duplicated(keep="last")]
    ref = RI.zscore(lagged.reindex(lagged.index.union(BDAYS)).ffill().reindex(BDAYS), 252)
    assert np.allclose(x.dropna(), ref.dropna())


def test_v1_path_unchanged():
    # build_inputs still returns exactly the 8 frozen inputs
    assert RI.INPUT_NAMES == ["vix_z", "dvol_z", "dxy_60d", "stlfsi", "fund_z30", "stable_g30", "gold_vs_btc_60d", "dfii10_chg20"]
    sig = inspect.signature(E.prepare)
    assert all(p.default is None for p in sig.parameters.values())  # every new parameter defaults to v1 behaviour
    assert inspect.signature(E.run_config).parameters["label_key"].default is None
    assert inspect.signature(E.prereg_label).parameters["label_names"].default is None
    # prereg_label default == v1 formula on BASKET11
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2021-01-01", periods=120)
    C = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (120, len(L.BASKET_V2 + ["MU", "DLR", "FCX"]))), axis=0)),
                     index=idx, columns=L.BASKET_V2 + ["MU", "DLR", "FCX"])
    r = C[L.BASKET11].pct_change()
    b = r.mean(axis=1, skipna=True).where(r.notna().any(axis=1))
    lg = np.log1p(b)
    f20 = np.expm1(lg[::-1].rolling(20).sum()[::-1].shift(-1))
    v1 = (f20 > 0).astype(float).where(f20.notna())
    assert E.prereg_label(C).equals(v1)
    assert E.prereg_label(C, None).equals(v1)
    assert not E.prereg_label(C, L.BASKET_V2).equals(v1)


def test_run_config_label_selection_default_is_v1(monkeypatch):
    idx = pd.bdate_range("2021-01-01", periods=300)
    zero = pd.Series(0.0, index=idx)
    P = dict(sample=idx, C=pd.DataFrame({"a": 1.0}, index=idx), X=pd.DataFrame(np.zeros((300, 2)), index=idx),
             next_ret=zero, label=pd.Series(1.0, index=idx), label_prereg=pd.Series(0.0, index=idx),
             Wb=pd.DataFrame({"a": 1.0}, index=idx))
    seen = []
    monkeypatch.setattr(E.M, "fit_p", lambda cfg, X, nr, lab, tr, seed: (seen.append(float(np.nanmean(lab))), np.ones(len(X)))[1])
    monkeypatch.setattr(E, "books", lambda P_, w: {"base": zero, "costs_x2": zero, "delay1": zero})
    E.run_config(P, "logit", {"base": zero, "costs_x2": zero, "delay1": zero})
    E.run_config(P, "logit_prereg", {"base": zero, "costs_x2": zero, "delay1": zero})
    E.run_config(P, "logit", {"base": zero, "costs_x2": zero, "delay1": zero}, label_key="label_prereg")
    n = len(seen) // 3
    assert set(seen[:n]) == {1.0} and set(seen[n:2 * n]) == {0.0} and set(seen[2 * n:]) == {0.0}
