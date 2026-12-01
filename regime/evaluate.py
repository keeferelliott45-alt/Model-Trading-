"""Layer A evaluation (D-034): p_t-scaled 9-name risk-on basket vs the same basket unscaled, through the shared harness.

Basket: inverse 60-day-vol weights normalised to exposure 1, daily rebalance. Decision at close t, fill at close t+1
(`connectors.layerab.period_returns`), costs from validation.costs via validation.stress.run_book (delay=0, delay is in R).
One model per CPCV split (D-026). Split Sharpe = annualised (252) Sharpe of the daily (scaled - unscaled) net difference on the
split's test rows; undefined/flat -> 0 (D-031).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from connectors import layerab as L
from regime import inputs as RI
from regime import models as M
from validation.cpcv import cpcv_splits
from validation.stress import run_book

# trading-day horizons -> calendar-day purge widths on a Mon-Fri index (covers weekends): 1 td -> 3 d, 20 td -> 28 d
HORIZON = {"hmm2": pd.Timedelta(days=3), "hmm3": pd.Timedelta(days=3), "logit": pd.Timedelta(days=28),
           "logit_prereg": pd.Timedelta(days=28)}


def inverse_vol_basket(C: pd.DataFrame, win: int = 60) -> pd.DataFrame:
    """Weights decided at close t (sum to 1 over names with a valid 60d vol and a price)."""
    r = C.pct_change()
    vol = r.rolling(win, min_periods=40).std()
    inv = (1.0 / vol).where(C.notna() & vol.gt(0))
    return inv.div(inv.sum(axis=1), axis=0).fillna(0.0)


def basket_labels(C: pd.DataFrame, Wb: pd.DataFrame):
    """next_ret[t] = sum_i Wb[t,i] r[t+1,i] (next-day basket return); label[t] = 1 if the compounded 20-day forward basket return > 0."""
    r = C.pct_change()
    next_ret = (Wb * r.shift(-1).fillna(0.0)).sum(axis=1).where(r.shift(-1).notna().any(axis=1))
    b = (Wb.shift(1) * r).sum(axis=1)  # realised daily basket return on day s with weights decided at s-1
    lg = np.log1p(b)
    fwd20 = np.expm1(lg[::-1].rolling(20).sum()[::-1].shift(-1))  # compounded over t+1 .. t+20
    label = (fwd20 > 0).astype(float).where(fwd20.notna())
    return next_ret, label


def prereg_label(Cfull: pd.DataFrame, label_names=None) -> pd.Series:
    """D-035: prereg §2 label = equal-weight 11-asset basket, each asset from when it exists, compounded over t+1..t+20, > 0.
    `label_names` (default BASKET11 = v1) lets V2-H3 use the 9-asset v2 basket."""
    r = Cfull[list(label_names) if label_names is not None else L.BASKET11].pct_change()
    b = r.mean(axis=1, skipna=True).where(r.notna().any(axis=1))  # equal weight over assets with a return that day
    lg = np.log1p(b)
    fwd20 = np.expm1(lg[::-1].rolling(20).sum()[::-1].shift(-1))
    return (fwd20 > 0).astype(float).where(fwd20.notna())


def prepare(names=None, universe=None, label_names=None, extra_inputs=None):
    """Defaults reproduce v1 exactly. V2-H3 passes names (risk-on basket), universe (all panel columns, must contain BTC and GLD),
    label_names (prereg label basket) and extra_inputs (frame on the business-day index, appended to the 8 frozen inputs)."""
    Cfull, Vfull = L.basket_panel(universe if universe is not None else L.BASKET11)
    names = list(names) if names is not None else L.BASKET9
    C, V = Cfull[names], Vfull[names]
    Wb = inverse_vol_basket(C)
    next_ret, label = basket_labels(C, Wb)
    raw = L.macro_series()
    X = RI.build_inputs(raw, Cfull["BTC"], Cfull["GLD"], Cfull.index, L.LAGS)
    if extra_inputs is not None:
        X = pd.concat([X, extra_inputs.reindex(X.index)], axis=1)
    first = RI.sample_start(X)
    last_ok = Cfull.index[-4]  # R at offset 2 needs t+3
    sample = X.dropna().index
    sample = sample[(sample >= first) & (sample <= last_ok)]
    cm, sigma, adv, f1, f2 = L.cost_context(Cfull, Vfull, names)
    R1, R2 = L.period_returns(C, 1), L.period_returns(C, 2)
    bench = {"btc": L.period_returns(Cfull[["BTC"]], 1)["BTC"].reindex(sample),
             "gld": L.period_returns(Cfull[["GLD"]], 1)["GLD"].reindex(sample)}
    label_prereg = prereg_label(Cfull, label_names)
    return dict(label_prereg=label_prereg, C=C, Cfull=Cfull, Wb=Wb, next_ret=next_ret, label=label, X=X, sample=sample, cm=cm, sigma=sigma, adv=adv,
                f1=f1, f2=f2, R1=R1, R2=R2, bench=bench, names=names)


def books(P: dict, w_sample: pd.DataFrame) -> dict:
    """Net returns {base, costs_x2, delay1} (indexed by the sample dates) of target weights decided at those dates."""
    s = P["sample"]
    kw = dict(cost_model=P["cm"], sigma_daily=P["sigma"].reindex(s), adv_usd=P["adv"].reindex(s), delay=0)
    w = w_sample.reindex(columns=P["names"]).fillna(0.0)
    return {"base": run_book(w, P["R1"].reindex(s), funding=P["f1"].reindex(s), **kw)["net"],
            "costs_x2": run_book(w, P["R1"].reindex(s), funding=P["f1"].reindex(s), cost_multiplier=2.0, **kw)["net"],
            "delay1": run_book(w, P["R2"].reindex(s), funding=P["f2"].reindex(s), **kw)["net"]}


def sharpe_rows(x: np.ndarray, ppy: int = L.PPY) -> float:
    x = x[~np.isnan(x)]
    sd = x.std(ddof=1) if len(x) > 1 else np.nan
    return float(x.mean() / sd * np.sqrt(ppy)) if sd and sd > 0 else 0.0  # D-031: flat -> 0


def run_config(P: dict, cfg: str, unscaled: dict, seed: int = 0, label_key: str | None = None):
    """Returns (splits_df, pooled p Series, pooled diff nets {base,costs_x2,delay1}, pooled scaled nets)."""
    s = P["sample"]
    pos = P["C"].index.get_indexer(s)
    X = P["X"].loc[s].to_numpy(float)
    nr = P["next_ret"].reindex(s).to_numpy(float)
    lab = P[label_key or ("label_prereg" if cfg == "logit_prereg" else "label")].reindex(s).to_numpy(float)
    Wb = P["Wb"].reindex(s)
    splits = cpcv_splits(s, label_horizon=HORIZON[cfg])
    rows, psum, pcnt = [], np.zeros(len(s)), np.zeros(len(s))
    for i, sp in enumerate(splits):
        p = M.fit_p(cfg, X, nr, lab, sp.train_idx, seed)
        nets = books(P, Wb.mul(p, axis=0))
        rec = {"config": cfg, "split": i, "n_train": len(sp.train_idx), "n_test": len(sp.test_idx)}
        for key, col in (("base", "sharpe"), ("costs_x2", "sharpe_costx2"), ("delay1", "sharpe_delay1")):
            d = (nets[key] - unscaled[key]).to_numpy(float)
            rec[col] = sharpe_rows(d[sp.test_idx])
        rec["sharpe_scaled_book"] = sharpe_rows(nets["base"].to_numpy(float)[sp.test_idx])
        rec["sharpe_unscaled_book"] = sharpe_rows(unscaled["base"].to_numpy(float)[sp.test_idx])
        rows.append(rec)
        psum[sp.test_idx] += p[sp.test_idx]
        pcnt[sp.test_idx] += 1
    pooled = pd.Series(psum / np.maximum(pcnt, 1), index=s, name=f"p_{cfg}")
    sc = books(P, Wb.mul(pooled, axis=0))
    diff = {k: sc[k] - unscaled[k] for k in sc}
    return pd.DataFrame(rows), pooled, diff, sc
