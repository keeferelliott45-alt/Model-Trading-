"""V3-H11 quant layer (prereg v3): Layer B trend on the v2 basket (weekly, 25% hysteresis, 10% vol target) plus a positioning veto, in two configs.

Veto (z-scores come from connectors/macro_v3.veto_inputs, each used only after its publication/knowledge date):
  - no NEW longs in GLD/SLV when the CFTC COT managed-money net long z (156 weeks) > 2;
  - no NEW shorts in equities (AMD, AVGO, CEG, CRWV, IREN) when the FINRA days-to-cover z (2 years) > 2;
  - no NEW BTC/ETH longs when the 7-day funding z (252 days) > 2.
  "No new longs" is applied to the rebalance target T given the held weight H: T' = min(T, max(H, 0)) (the held long may stay or shrink, nothing is added and a
  short is never flipped into a long); "no new shorts": T' = max(T, min(H, 0)). The 25% hysteresis band is then applied to T'. A missing z means veto off.
`raw`: trend signal on raw prices. `resid`: trend signal on cumulated residual returns against a sector proxy (AMD, AVGO, CRWV vs SMH; CEG vs XLU; IREN vs BTC and
  SMH jointly; ETH vs BTC; BTC, GLD, SLV raw) with 252-day rolling betas estimated through t only. Positions are taken in the asset itself (no proxy hedge) and
  sized with the asset's own EWMA vol. An asset has a `resid` signal only after 252 days of beta history plus the 257 rows the trend rule needs.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from trend import layer_b as B

EQUITIES = ["AMD", "AVGO", "CEG", "CRWV", "IREN"]
Z_LIMIT = 2.0
BETA_WIN = 252
PROXY = {"AMD": ["SMH"], "AVGO": ["SMH"], "CRWV": ["SMH"], "CEG": ["XLU"], "IREN": ["BTC", "SMH"], "ETH": ["BTC"]}


def veto_flags(Z: pd.DataFrame, columns) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(no_new_long, no_new_short) boolean frames on Z's index for `columns`; NaN z -> False."""
    Z = Z.reindex(columns=list(columns))
    vl = pd.DataFrame(False, index=Z.index, columns=Z.columns)
    vs = pd.DataFrame(False, index=Z.index, columns=Z.columns)
    for a in ("GLD", "SLV", "BTC", "ETH"):
        if a in vl:
            vl[a] = (Z[a] > Z_LIMIT).fillna(False)
    for a in EQUITIES:
        if a in vs:
            vs[a] = (Z[a] > Z_LIMIT).fillna(False)
    return vl, vs


def rolling_betas(ra: pd.Series, rp: pd.DataFrame, win: int = BETA_WIN) -> pd.DataFrame:
    """Rolling OLS slopes of ra on the columns of rp over the window ending at t (inclusive, no later data). NaN until `win` complete pairs."""
    k = rp.shape[1]
    if k == 1:
        x = rp.iloc[:, 0]
        b = ra.rolling(win, min_periods=win).cov(x) / x.rolling(win, min_periods=win).var()
        return b.to_frame(rp.columns[0])
    x1, x2 = rp.iloc[:, 0], rp.iloc[:, 1]
    v1, v2 = x1.rolling(win, min_periods=win).var(), x2.rolling(win, min_periods=win).var()
    c12 = x1.rolling(win, min_periods=win).cov(x2)
    c1, c2 = ra.rolling(win, min_periods=win).cov(x1), ra.rolling(win, min_periods=win).cov(x2)
    det = v1 * v2 - c12 ** 2
    return pd.DataFrame({rp.columns[0]: (c1 * v2 - c2 * c12) / det, rp.columns[1]: (c2 * v1 - c1 * c12) / det})


def residual_prices(C: pd.DataFrame, proxies: pd.DataFrame, win: int = BETA_WIN) -> pd.DataFrame:
    """Signal price index per asset: raw close for assets without a proxy, else cumprod(1 + residual return) where residual = r_a - sum beta_k r_k,
    betas from the trailing `win` rows ending at t. NaN until the betas exist."""
    allp = pd.concat([C, proxies.reindex(C.index).drop(columns=[c for c in proxies.columns if c in C.columns], errors="ignore")], axis=1)
    R = allp.pct_change(fill_method=None)
    out = C.copy()
    for a, ps in PROXY.items():
        if a not in C.columns:
            continue
        beta = rolling_betas(R[a], R[ps], win)
        resid = R[a] - (beta * R[ps]).sum(axis=1, min_count=len(ps))
        out[a] = (1.0 + resid).cumprod()
    return out


def quant_weights(P: pd.DataFrame, P_sig: pd.DataFrame, veto_long: pd.DataFrame | None = None, veto_short: pd.DataFrame | None = None,
                  tgt: float = B.TGT_VOL, band: float = B.HYST):
    """Decision weights on every row (held between weekly rebalances). P = traded close (vol), P_sig = prices the trend rule reads.
    With no veto and P_sig = P this is exactly trend.layer_b.basket_weights. Returns (W, stats) where stats counts, per asset, rebalances with veto
    active and rebalances where the veto changed the target."""
    vol = B.ewma_vol(P)
    sig = B.trend_signal(P_sig)
    ok = sig.notna() & vol.gt(0)
    n = ok.sum(axis=1).replace(0, np.nan)
    tw = (sig * tgt / vol).where(ok).div(n, axis=0)
    start = tw.dropna(how="all").index[0]
    dates = B.week_ends(P.index)
    dates = dates[dates >= start]
    held = pd.Series(0.0, index=P.columns)
    rows, active, bound = {}, pd.Series(0, index=P.columns), pd.Series(0, index=P.columns)
    for d in dates:
        T = tw.loc[d].fillna(0.0)
        T0 = T
        if veto_long is not None:
            vl = veto_long.loc[d].reindex(P.columns).fillna(False).astype(bool)
            vs = veto_short.loc[d].reindex(P.columns).fillna(False).astype(bool)
            T = T.where(~vl, np.minimum(T, np.maximum(held, 0.0)))
            T = T.where(~vs, np.maximum(T, np.minimum(held, 0.0)))
            active += (vl | vs).astype(int)
            bound += ((T - T0).abs() > 1e-15).astype(int)
        change = (T - held).abs()
        trade = ~(change < band * T.abs())
        held = held.where(~trade, T)
        rows[d] = held.copy()
    held_df = pd.DataFrame(rows).T.reindex(columns=P.columns)
    W = held_df.reindex(P.index).ffill().fillna(0.0)
    W.loc[W.index < dates[0]] = 0.0
    return W, {"n_rebalances": len(dates), "veto_active": active, "veto_binding": bound, "avail": ok}
