"""Cost model (D-012, D-014, D-022). Funding/borrow accrue on held `weights`; fee/slippage on |weights - prev_weights|. sigma/adv may be frame, per-asset Series or scalar; unknown venue raises KeyError."""
from __future__ import annotations

import numpy as np
import pandas as pd


def _bcast(x, like: pd.DataFrame) -> pd.DataFrame:
    if isinstance(x, pd.DataFrame):
        return x.reindex(index=like.index, columns=like.columns)
    if isinstance(x, pd.Series):
        return pd.DataFrame(np.tile(x.reindex(like.columns).to_numpy(float), (len(like), 1)), index=like.index, columns=like.columns)
    return pd.DataFrame(float(x), index=like.index, columns=like.columns)


class CostModel:
    def __init__(self, venue, capital=100_000, fee_bps=None, borrow_annual=None, slippage_Y=1.0, periods_per_year=365):
        self.venue = dict(venue)
        self.capital = float(capital)
        self.fee_bps = dict(fee_bps) if fee_bps is not None else {"hyperliquid": 9.5, "other": 5.0}
        self.borrow_annual = dict(borrow_annual) if borrow_annual is not None else {"CRWV": 0.03, "default": 0.005}
        self.slippage_Y = float(slippage_Y)
        self.periods_per_year = periods_per_year

    def costs(self, weights, prev_weights_from_shift, sigma_daily, adv_usd, funding=None, multiplier=1.0) -> pd.DataFrame:
        w = weights.astype(float).fillna(0.0)
        prev = prev_weights_from_shift.reindex(index=w.index, columns=w.columns).astype(float).fillna(0.0)
        dw = (w - prev).abs()
        venues = pd.Series([self.venue[a] for a in w.columns], index=w.columns)
        is_hl = (venues == "hyperliquid").to_numpy()
        fee_rate = np.array([self.fee_bps[v] / 1e4 for v in venues])
        fee = (dw * fee_rate).sum(axis=1)
        sigma = _bcast(sigma_daily, w).fillna(0.0)
        adv = _bcast(adv_usd, w)
        slip = (dw * self.slippage_Y * sigma * np.sqrt(dw * self.capital / adv)).sum(axis=1)
        if funding is not None:
            f = funding.reindex(index=w.index, columns=w.columns).fillna(0.0)
            fund = (w * f).loc[:, is_hl].sum(axis=1)
        else:
            fund = pd.Series(0.0, index=w.index)
        brate = np.array([self.borrow_annual.get(a, self.borrow_annual.get("default", 0.005)) for a in w.columns])
        short = (-w).clip(lower=0.0)
        borrow = (short * brate / self.periods_per_year).loc[:, ~is_hl].sum(axis=1)
        out = pd.DataFrame({"fee": fee, "slippage": slip, "funding": fund, "borrow": borrow}) * multiplier
        out["total"] = out[["fee", "slippage", "funding", "borrow"]].sum(axis=1)
        return out
