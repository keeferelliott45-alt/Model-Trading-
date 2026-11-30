"""Layer D through the shared harness (T4.3). Reported only: excluded from all pass/fail evidence (prereg section 2, D-012).

Weights are the frozen factors.v2_backtest rules (top_n=30, k=5, band=4, 25% partial rebalance, PIT universe, isRwa excluded),
unchanged. Book: R[t] = C[t+1h+24h] / C[t+1h] - 1 on daily decision stamps (1-bar fill delay inside R, as in
xsection/layer_c/book.py), validation.stress.run_book(delay=0), prereg costs (Hyperliquid for every coin, D-022 capital).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from factors import adapter
from factors import v2_backtest as v2
from validation.costs import CostModel
from validation.report_card import split_sharpes
from validation.stress import run_book
from xsection.layer_c import book, data

CONFIGS = {"5factor": None, "lowvol_only": ["lowvol"]}
H = 24
CAPITAL = 100_000  # D-022


def weights(config: str) -> pd.DataFrame:
    """Daily target weights exactly as v2_backtest.backtest(top_n=30, only=...).attrs['weights'] (index = bar open stamps)."""
    return v2.backtest(top_n=30, only=CONFIGS[config]).attrs["weights"]


def signals(config: str, w: pd.DataFrame | None = None) -> pd.DataFrame:
    return adapter.to_signals(weights(config) if w is None else w)


def period_returns(C: pd.DataFrame, stamps, offset: int = 1) -> pd.DataFrame:
    """R[t] = C[t+offset+24h] / C[t+offset] - 1 (offset=1: the 1-bar fill delay is inside R; offset=2: +1 extra bar)."""
    return book.period_returns(C, H, offset).reindex(pd.DatetimeIndex(stamps))


def make_panel():
    """Hourly C, QV, funding and the daily-stamp inputs shared by every config."""
    C, _, _, QV = data.load_panel()
    F = data.funding_panel(C.index, C.columns)
    sig, adv = book.trailing_daily(C, QV)
    return C, QV, F, sig, adv


def run_nets(w: pd.DataFrame, C, F, sig, adv) -> dict:
    """Net daily returns {base, costs_x2, delay1} on the decision stamps of w, plus the aligned weights."""
    stamps = pd.DatetimeIndex(w.index)
    if not stamps.isin(C.index).all():
        raise ValueError("decision stamps not on the hourly grid")
    W = w.reindex(columns=C.columns, fill_value=0.0).fillna(0.0)
    cm = CostModel({c: "hyperliquid" for c in C.columns}, capital=CAPITAL, periods_per_year=365)
    R1, R2 = period_returns(C, stamps, 1), period_returns(C, stamps, 2)
    f1 = book.funding_window(F, H, 1).reindex(stamps)
    f2 = book.funding_window(F, H, 2).reindex(stamps)
    kw = dict(cost_model=cm, sigma_daily=sig.reindex(stamps), adv_usd=adv.reindex(stamps), delay=0)
    return {"base": run_book(W, R1, funding=f1, **kw)["net"],
            "costs_x2": run_book(W, R1, funding=f1, cost_multiplier=2.0, **kw)["net"],
            "delay1": run_book(W, R2, funding=f2, **kw)["net"], "weights": W}


def split_sharpes_d(net: pd.Series, splits, timestamps) -> np.ndarray:
    """Annualised (365) Sharpe of the full-history net on each split's test stamps; flat/undefined -> 0 (D-031)."""
    return np.nan_to_num(split_sharpes(net, splits, timestamps, 365), nan=0.0)
