"""Long-history check of spec v2 on DAILY CoinMetrics data 2018-2026, survivorship-reduced (dead coins included).
Daily analogues of the 5 factors; point-in-time universe = top-N by est. market cap with >=60d history and liquidity filter;
excludes stablecoins / wrapped / pegged assets. Entry next day (1-day delay), hold 1 day, 10 bps per unit turnover (conservative)."""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

from research.portfolio_core import hysteresis_target

ROOT = Path(__file__).resolve().parents[1]
COST, LAM = 0.0010, 0.25
NOT_RISK = {"usdt", "usdc", "dai", "busd", "tusd", "usdp", "pax", "gusd", "husd", "ust", "usdd", "frax", "lusd", "susd", "eurs", "eurt", "fdusd",
            "pyusd", "usde", "usds", "wbtc", "weth", "steth", "wsteth", "reth", "cbeth", "cbbtc", "btcb", "renbtc", "hbtc", "xaut", "paxg", "wbeth",
            "beth", "frxeth", "sfrxeth", "meth", "ezeth", "weeth", "tbtc", "usdt_eth", "usdc_eth", "usdt_trx", "leo"}


def load():
    df = pd.read_parquet(ROOT / "data" / "cm_daily.parquet")
    df = df[~df.asset.isin(NOT_RISK) & ~df.asset.str.contains("_")]
    P = df.pivot_table(index="time", columns="asset", values="PriceUSD")
    V = df.pivot_table(index="time", columns="asset", values="volume_reported_spot_usd_1d").reindex_like(P)
    M = df.pivot_table(index="time", columns="asset", values="CapMrktEstUSD").reindex_like(P)
    r = np.log(P).diff()
    stable = r.rolling(90, min_periods=30).std() < 0.005  # pegged things that slipped the name filter
    P = P.mask(stable)
    return P, V, M


def run(top_n=30, k=5, band=4, lam=LAM, start="2018-06-01", min_vol=1e6):
    P, V, M = load()
    lc = np.log(P)
    r = {d: lc - lc.shift(d) for d in (1, 2, 4, 7)}
    r1 = lc.diff()
    lv = np.log1p(V)
    fac = {"momentum": r[7] - r[1], "reversal": -r[1], "trend": sum(np.sign(r[d]) for d in (1, 2, 4, 7)) / 4,
           "lowvol": -r1.rolling(14, min_periods=10).std(), "illiq": -(lv - lv.rolling(7, min_periods=5).mean()) / lv.rolling(7, min_periods=5).std()}
    age = P.notna().cumsum()
    cap = M.where((age >= 60) & (V.rolling(7, min_periods=5).median() >= min_vol))
    uni = cap.rank(axis=1, ascending=False) <= top_n
    fwd = lc.shift(-2) - lc.shift(-1)  # signal at day t close, enter t+1 close, exit t+2 close
    prev = pd.Series(0.0, index=P.columns)
    rows = []
    for t in P.index[P.index >= start]:
        u = uni.loc[t].fillna(False)
        if u.sum() < 2 * (k + band) or fwd.loc[t].isna().all():
            continue
        z = pd.DataFrame({n: f.loc[t][u] for n, f in fac.items()})
        z = (z.rank(pct=True) - 0.5); z = z / z.std()
        s = z.mean(axis=1).dropna()
        tgt = hysteresis_target(s, prev.reindex(s.index, fill_value=0.0), k=k, band=band).reindex(P.columns, fill_value=0.0)
        w = (1 - lam) * prev + lam * tgt
        w[~u.reindex(P.columns, fill_value=False)] *= (1 - lam)
        f = fwd.loc[t]
        w[f.isna() & (w != 0)] = 0.0  # coin died / stopped trading: position marked flat at last price (loss already in prior returns)
        tv = float((w - prev).abs().sum())
        gross = float((w * f.fillna(0.0)).sum())
        rows.append((t, gross, gross - COST * tv, tv))
        prev = w
    return pd.DataFrame(rows, columns=["t", "gross", "net", "turn"]).set_index("t")


if __name__ == "__main__":
    sh = lambda z: z.mean() / z.std() * np.sqrt(365) if z.std() > 0 else np.nan
    out = []
    for n in (20, 30, 50):
        x = run(top_n=n)
        x.to_csv(ROOT / "reports" / f"v2_daily_cm_top{n}.csv")
        eq = x.net.cumsum()
        yr = x.net.groupby(x.index.year).apply(sh).round(2).to_dict()
        res = dict(top_n=n, days=len(x), net_bps=x.net.mean() * 1e4, turnover=x.turn.mean(), sharpe=sh(x.net), maxdd=float((eq - eq.cummax()).min()),
                   pos_years=sum(v > 0 for v in yr.values()), by_year=yr)
        out.append(res)
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in res.items()}, flush=True)
    pd.DataFrame(out).to_csv(ROOT / "reports" / "v2_validation_longhistory.csv", index=False)
    print("DONE")
