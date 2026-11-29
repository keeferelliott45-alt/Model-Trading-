"""Stress suite. Position at row t = weights[t - delay]; asset_returns row t is earned by the position held at row t. max_dd is negative on compounded equity; ann_return = mean * periods_per_year."""
from __future__ import annotations

import numpy as np
import pandas as pd

CARVES = {
    "carve_2018": ("2018-01-01", "2018-12-31"),
    "carve_mar2020": ("2020-02-15", "2020-04-30"),
    "carve_2022": ("2022-05-01", "2022-12-31"),
    "carve_2024": ("2024-01-01", "2024-12-31"),
}


def run_book(weights, asset_returns, cost_model, sigma_daily, adv_usd, funding=None, delay=1,
             cost_multiplier=1.0, spread_mult=None) -> pd.DataFrame:
    pos = weights.shift(delay).fillna(0.0)
    rets = asset_returns.reindex(index=pos.index, columns=pos.columns).fillna(0.0)
    gross = (pos * rets).sum(axis=1)
    c = cost_model.costs(pos, pos.shift(1), sigma_daily, adv_usd, funding=funding, multiplier=cost_multiplier)
    total = c["total"]
    if spread_mult is not None:
        m = spread_mult.reindex(pos.index).fillna(1.0)
        total = total + c["fee"] * (m - 1.0)
    return pd.DataFrame({"gross": gross, "costs": total, "net": gross - total})


def metrics(net: pd.Series, periods_per_year=365) -> dict:
    net = net.dropna()
    n = len(net)
    if n < 2:
        return {"sharpe": np.nan, "ann_return": np.nan, "max_dd": np.nan, "n_periods": n}
    sd = net.std(ddof=1)
    eq = (1.0 + net).cumprod()
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq.to_numpy()]))[1:]
    return {"sharpe": float(net.mean() / sd * np.sqrt(periods_per_year)) if sd > 0 else np.nan,
            "ann_return": float(net.mean() * periods_per_year),
            "max_dd": float((eq.to_numpy() / peak - 1.0).min()), "n_periods": n}


def stress_nets(weights, asset_returns, cost_model, sigma_daily, adv_usd, funding=None, dvol=None) -> dict:
    kw = dict(weights=weights, asset_returns=asset_returns, cost_model=cost_model, sigma_daily=sigma_daily,
              adv_usd=adv_usd, funding=funding)
    out = {"base": run_book(**kw)["net"],
           "costs_x2": run_book(**kw, cost_multiplier=2.0)["net"],
           "delay_plus_1": run_book(**kw, delay=2)["net"]}
    if dvol is not None:
        hi = dvol > dvol.quantile(0.9)
        out["spreads_x3"] = run_book(**kw, spread_mult=1.0 + 2.0 * hi.astype(float))["net"]
    return out


def stress_suite(weights, asset_returns, cost_model, sigma_daily, adv_usd, funding=None, dvol=None,
                 periods_per_year=365) -> pd.DataFrame:
    nets = stress_nets(weights, asset_returns, cost_model, sigma_daily, adv_usd, funding, dvol)
    rows = {k: metrics(v, periods_per_year) for k, v in nets.items() if k != "spreads_x3"}
    base = nets["base"]
    for name, (a, b) in CARVES.items():
        rows[name] = metrics(base.loc[a:b], periods_per_year)
    if "spreads_x3" in nets:
        rows["spreads_x3"] = metrics(nets["spreads_x3"], periods_per_year)
    return pd.DataFrame(rows).T[["sharpe", "ann_return", "max_dd", "n_periods"]]
