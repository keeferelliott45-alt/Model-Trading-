"""Layer B (T4.2, D-034): time-series trend on the 11-asset basket + the 20-ETF benchmark, through the shared harness.

basket11: signal = mean of sign(P[t-5]/P[t-5-L] - 1), L = 21, 63, 126, 252 trading days (all four must exist: listing + 252 d);
ex-ante vol = 60-day EWMA (span 60, min 40) of daily returns x sqrt(252); weight = signal x 0.10 / vol / N_available;
weekly rebalance at the last trading day of each week (decided at that close, filled at the next close);
hysteresis: skip a change smaller than 25% of the asset's target weight.
etf20: trend/tsmom.py rules unchanged (12-1 month sign, 10% vol, monthly); only the execution is the harness' (decision at the
last trading day of the month, fill next close) and the cost model is the non-Hyperliquid one.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from connectors import layerab as L
from trend import tsmom
from validation.cpcv import cpcv_splits
from validation.stress import run_book

LOOKBACKS = (21, 63, 126, 252)
SKIP = 5
TGT_VOL = 0.10
HYST = 0.25
HORIZON = pd.Timedelta(days=8)   # 6 trading days (calendar width that covers weekends)
EMBARGO = pd.Timedelta(days=30)  # monthly-lookback labels (prereg §1)


def trend_signal(P: pd.DataFrame, lookbacks=LOOKBACKS, skip: int = SKIP) -> pd.DataFrame:
    """Mean of sign(P[t-skip]/P[t-skip-L] - 1) over the lookbacks; NaN unless every lookback exists. Uses prices <= t-skip only."""
    Ps = P.shift(skip)
    parts = [np.sign(Ps / Ps.shift(L_) - 1.0) for L_ in lookbacks]
    stack = np.stack([p.to_numpy(float) for p in parts])
    out = np.where(np.isnan(stack).any(axis=0), np.nan, stack.mean(axis=0))
    return pd.DataFrame(out, index=P.index, columns=P.columns)


def ewma_vol(P: pd.DataFrame) -> pd.DataFrame:
    return P.pct_change().ewm(span=60, min_periods=40).std() * np.sqrt(252)


def target_weights(P: pd.DataFrame, tgt_vol: float = TGT_VOL):
    """Daily target weights (decided at close t) = signal x tgt_vol / vol / N_available; NaN where not available."""
    sig = trend_signal(P)
    vol = ewma_vol(P)
    ok = sig.notna() & vol.gt(0)
    n = ok.sum(axis=1).replace(0, np.nan)
    w = (sig * tgt_vol / vol).where(ok).div(n, axis=0)
    return w, sig


def week_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Last trading day (row) of each calendar week of the index."""
    s = pd.Series(index, index=index)
    return pd.DatetimeIndex(s.groupby(index.to_period("W")).max().to_numpy())


def hysteresis_path(target: pd.DataFrame, dates: pd.DatetimeIndex, band: float = HYST) -> pd.DataFrame:
    """Held weights at each rebalance date: skip the change for an asset when |T - H| < band x |T| (T = new target, H = held)."""
    held = pd.Series(0.0, index=target.columns)
    rows = {}
    for d in dates:
        T = target.loc[d].fillna(0.0)
        change = (T - held).abs()
        trade = ~(change < band * T.abs())
        held = held.where(~trade, T)
        rows[d] = held.copy()
    return pd.DataFrame(rows).T.reindex(columns=target.columns)


def basket_weights(P: pd.DataFrame):
    """Decision weights on every row (held between weekly rebalances), plus the raw signal on rebalance dates."""
    tw, sig = target_weights(P)
    start = tw.dropna(how="all").index[0]
    dates = week_ends(P.index)
    dates = dates[dates >= start]
    held = hysteresis_path(tw, dates)
    W = held.reindex(P.index).ffill().fillna(0.0)
    W.loc[W.index < dates[0]] = 0.0
    return W, sig.loc[dates], dates


def etf_cached():
    C, V = L.yf_panel(list(tsmom.ETFS), start="2006-01-01", tag="etf")
    return C, V


def etf_decision_weights():
    """trend/tsmom.py rules unchanged (its get() is pointed at the cached download). tsmom's W[t] is the position earning r[t]
    (decided one row earlier); the harness decision weight at row s is therefore W[s+2] (decide s, fill s+1, earn from s+1)."""
    C0, V0 = etf_cached()
    orig = tsmom.get
    tsmom.get = lambda: C0
    try:
        net, W, sig = tsmom.run()
    finally:
        tsmom.get = orig
    C = C0.ffill(limit=3)
    D = W.reindex(C.index).shift(-2).fillna(0.0)
    return C, V0.reindex(C.index), D, sig


def _hmm_free_books(C, V, W, names, funding=True, hl=L.HL):
    cm, sigma, adv, f1, f2 = L.cost_context(C, V, names, hl=hl, with_funding=funding)
    R1, R2 = L.period_returns(C[names], 1), L.period_returns(C[names], 2)
    return cm, sigma, adv, f1, f2, R1, R2


def run_nets(C, V, W, names, funding=True, hl=L.HL) -> dict:
    """{base, costs_x2, delay1} net returns on rows with a complete t+3 window."""
    cm, sigma, adv, f1, f2, R1, R2 = _hmm_free_books(C, V, W, names, funding, hl)
    keep = C.index[:-3]
    W = W.reindex(columns=names).fillna(0.0).reindex(keep)
    kw = dict(cost_model=cm, sigma_daily=sigma.reindex(keep), adv_usd=adv.reindex(keep), delay=0)
    z = lambda f: None if f is None else f.reindex(keep)
    return {"base": run_book(W, R1.reindex(keep), funding=z(f1), **kw)["net"],
            "costs_x2": run_book(W, R1.reindex(keep), funding=z(f1), cost_multiplier=2.0, **kw)["net"],
            "delay1": run_book(W, R2.reindex(keep), funding=z(f2), **kw)["net"]}


def split_sharpes_b(net: pd.Series, splits, ppy: int = L.PPY) -> np.ndarray:
    x = net.to_numpy(float)
    out = []
    for s in splits:
        v = x[s.test_idx]
        v = v[~np.isnan(v)]
        sd = v.std(ddof=1) if len(v) > 1 else np.nan
        out.append(float(v.mean() / sd * np.sqrt(ppy)) if sd and sd > 0 else 0.0)  # D-031
    return np.array(out)


def make_splits(index: pd.DatetimeIndex):
    return cpcv_splits(index, label_horizon=HORIZON, embargo=EMBARGO)
