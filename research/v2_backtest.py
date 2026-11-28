"""Validation of spec v2 (factor blend + hysteresis + partial rebalance) with:
  - point-in-time universe: at each date, top-N coins by trailing 30d dollar volume among coins with >=60d history (no future knowledge)
  - optional funding cost/credit on held positions (Hyperliquid hourly funding where available)
Full history (no training needed), 24h horizon, 1-bar delay, 6bps/turnover."""
from __future__ import annotations

import glob
import sys
import warnings
from pathlib import Path

sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

from research.portfolio_core import hysteresis_target

ROOT = Path(__file__).resolve().parents[1]
HZ, DELAY, COST, LAM = 24, 1, 0.0006, 0.25
EXCLUDE = {"XAU", "XAG", "COPPER", "CL", "NVDA", "QQQ", "SPY", "COIN", "MSTR", "MU", "CRWV", "AMD", "AVGO", "CEG", "FCX", "TSLA", "MSFT",
           "GOOGL", "META", "AMZN", "AAPL", "SPX", "XAUT", "PAXG", "USDC", "NATGAS", "BRENT", "HOOD", "PLTR", "ORCL", "INTC", "NFLX"}


def rwa_symbols() -> set[str]:
    """Bitget flags stock/commodity/ETF perps as isRwa; cached to data/rwa.json."""
    import json, requests
    cache = ROOT / "data" / "rwa.json"
    try:
        d = requests.get("https://api.bitget.com/api/v2/mix/market/contracts", params={"productType": "usdt-futures"}, timeout=(10, 30)).json()["data"]
        rwa = sorted({x["baseCoin"] for x in d if x.get("isRwa") == "YES"})
        cache.write_text(json.dumps(rwa))
    except Exception:  # noqa: BLE001
        rwa = json.loads(cache.read_text()) if cache.exists() else []
    return set(rwa) | EXCLUDE


def load(crypto_only: bool = True):
    C, V = {}, {}
    excl = rwa_symbols() if crypto_only else set()
    for f in glob.glob(str(ROOT / "data" / "bars" / "*.parquet")):
        s = Path(f).stem.replace("USDT", "")
        if s in excl:
            continue
        d = pd.read_parquet(f)
        d = d[~d.index.duplicated()]
        C[s] = d.c
        V[s] = d.qv if "qv" in d else d.v * d.c
    C = pd.DataFrame(C).sort_index()
    V = pd.DataFrame(V).reindex(C.index)
    return C, V


def factors(C: pd.DataFrame, V: pd.DataFrame) -> dict[str, pd.DataFrame]:
    lc = np.log(C)
    r = {k: lc - lc.shift(k) for k in (24, 48, 96, 168)}
    r1 = lc.diff()
    vol168 = r1.rolling(168, min_periods=134).std()
    lv = np.log1p(V)
    dvol_z = (lv - lv.rolling(168, min_periods=130).mean()) / lv.rolling(168, min_periods=130).std()
    return {"momentum": r[168] - r[24], "reversal": -r[24], "trend": sum(np.sign(r[k]) for k in (24, 48, 96, 168)) / 4,
            "lowvol": -vol168, "illiq": -dvol_z}


def pit_universe(C: pd.DataFrame, V: pd.DataFrame, top_n: int) -> pd.DataFrame:
    dv = V.rolling(24 * 30, min_periods=24 * 20).sum()
    age = C.notna().cumsum()
    dv = dv.where(age >= 24 * 60)
    rank = dv.rank(axis=1, ascending=False)
    return rank <= top_n


def funding_panel(index, cols, src: str = "funding_bitget") -> pd.DataFrame:
    F = {}
    for f in glob.glob(str(ROOT / "data" / src / "*.parquet")):
        c = Path(f).stem
        if c in cols:
            F[c] = pd.read_parquet(f).fundingRate
    if not F:
        return pd.DataFrame(0.0, index=index, columns=cols)
    F = pd.DataFrame(F)
    F = F[~F.index.duplicated()].reindex(index).fillna(0.0)
    return F.reindex(columns=cols, fill_value=0.0)


def backtest(top_n: int | None = 30, with_funding: bool = False, k: int = 5, band: int = 4, lam: float = LAM, start=None, only=None):
    C, V = load()
    if start:
        C, V = C[C.index >= start], V[V.index >= start]
    fac = factors(C, V)
    uni = pit_universe(C, V, top_n) if top_n else C.notna() & (C.notna().cumsum() >= 24 * 60)
    stamps = C.index[24 * 200::HZ]  # start after warm-up, one rebalance per day
    lc = np.log(C)
    fwd = lc.shift(-HZ - DELAY) - lc.shift(-DELAY)
    fund_cum = None
    if with_funding:
        Fh = funding_panel(C.index, C.columns)
        # hourly funding paid by longs (positive rate => longs pay); sum over the holding window t+1..t+24
        fund_cum = Fh.rolling(HZ).sum().shift(-HZ - DELAY)
    prev = pd.Series(0.0, index=C.columns)
    rows, rec_w, rec_c = [], {}, {}
    for t in stamps:
        if t not in fwd.index or fwd.loc[t].isna().all():
            continue
        u = uni.loc[t].fillna(False)
        if u.sum() < 2 * (k + band):
            continue
        z = pd.DataFrame({n: f.loc[t][u] for n, f in fac.items() if only is None or n in only})
        z = (z.rank(pct=True) - 0.5)
        z = z / z.std()
        s = z.mean(axis=1).dropna()
        cur = prev.reindex(s.index, fill_value=0.0)
        tgt = hysteresis_target(s, cur, k=k, band=band).reindex(C.columns, fill_value=0.0)
        w = (1 - lam) * prev + lam * tgt
        w[~u.reindex(C.columns, fill_value=False)] *= (1 - lam)  # coins leaving the universe decay out
        tv = float((w - prev).abs().sum())
        f = fwd.loc[t].fillna(0.0)
        gross = float((w * f).sum())
        fc = float((w * fund_cum.loc[t].fillna(0.0)).sum()) if with_funding else 0.0
        rows.append((t, gross, COST * tv, fc, gross - COST * tv - fc, tv, int(u.sum())))
        held = w.abs() > 1e-9
        rec_w[t] = w[held]; rec_c[t] = (w * f)[held]
        prev = w
    x = pd.DataFrame(rows, columns=["t", "gross", "cost", "funding", "net", "turn", "n_uni"]).set_index("t")
    x.attrs["weights"] = pd.DataFrame(rec_w).T.fillna(0.0)
    x.attrs["contrib"] = pd.DataFrame(rec_c).T.fillna(0.0)
    return x


def summarize(x: pd.DataFrame, label: str) -> dict:
    sh = lambda z: z.mean() / z.std() * np.sqrt(365) if z.std() > 0 else np.nan
    half = x.index[len(x) // 2]
    yr = x.net.groupby(x.index.year).apply(lambda z: z.mean() / z.std() * np.sqrt(365) if len(z) > 20 else np.nan).round(2).to_dict()
    eq = x.net.cumsum()
    return dict(label=label, days=len(x), net_bps=x.net.mean() * 1e4, gross_bps=x.gross.mean() * 1e4, funding_bps=x.funding.mean() * 1e4,
                turnover=x.turn.mean(), sharpe=sh(x.net), sharpe_h1=sh(x.net[x.index < half]), sharpe_h2=sh(x.net[x.index >= half]),
                maxdd=float((eq - eq.cummax()).min()), avg_universe=x.n_uni.mean(), by_year=yr)


if __name__ == "__main__":
    out = []
    for label, kw in (("old: fixed universe (all coins w/ history)", dict(top_n=None)),
                      ("PIT top-30 by 30d $vol", dict(top_n=30)),
                      ("PIT top-50 by 30d $vol", dict(top_n=50)),
                      ("PIT top-20 by 30d $vol", dict(top_n=20))):
        x = backtest(**kw)
        x.to_csv(ROOT / "reports" / f"v2_daily_{label.split(':')[0].replace(' ', '_').replace('/', '')}.csv")
        out.append(summarize(x, label))
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in out[-1].items()}, flush=True)
    pd.DataFrame(out).to_csv(ROOT / "reports" / "v2_validation_universe.csv", index=False)
    print("DONE")
