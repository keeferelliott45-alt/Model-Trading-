"""Daily FAKE-money paper run for spec v3. Ledger: paper/v3_daily.csv. No exchange keys, no orders."""
import sys, json, time, warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, requests
from connectors.collectors import bars
from research.v2_backtest import load, factors, pit_universe, backtest
from research.portfolio_core import hysteresis_target

FACTORS = sys.argv[sys.argv.index("--factors") + 1].split(",") if "--factors" in sys.argv else None  # None = all 5 (spec v3)
LEDGER = ROOT / "paper" / (sys.argv[sys.argv.index("--ledger") + 1] if "--ledger" in sys.argv else "v3_daily.csv")
COST, LAM, DELAY, HZ, TOPN, VOL_TGT = 0.0006, 0.25, 1, 24, 30, 0.20


def funding_paid(coins, start, end) -> pd.Series:
    """Sum of Bitget funding rates over [start, end) per coin (positive => longs pay)."""
    out = {}
    for c in coins:
        try:
            d = requests.get("https://api.bitget.com/api/v2/mix/market/history-fund-rate",
                             params={"symbol": f"{c}USDT", "productType": "usdt-futures", "pageSize": 20, "pageNo": 1}, timeout=(10, 30)).json()["data"]
            s = pd.Series({pd.Timestamp(int(x["fundingTime"]), unit="ms"): float(x["fundingRate"]) for x in d})
            out[c] = float(s[(s.index >= start) & (s.index < end)].sum())
        except Exception:  # noqa: BLE001
            out[c] = 0.0
        time.sleep(0.06)
    return pd.Series(out)


def main():
    if "--no-refresh" not in sys.argv:
        bars.run(n=150)
    C, V = load()
    L = pd.read_csv(LEDGER) if LEDGER.exists() else pd.DataFrame(columns=["signal_ts", "base_weights", "lev", "turnover", "gross", "funding", "net"])
    last_bar = C.index.max()
    for i, r in L.iterrows():
        if pd.isna(r.gross):
            e = pd.Timestamp(r.signal_ts) + pd.Timedelta(hours=DELAY); x = e + pd.Timedelta(hours=HZ)
            if x <= last_bar:
                w = pd.Series(json.loads(r.base_weights)) * r.lev
                px = lambda t: pd.Series({c: C[c].dropna().asof(t) for c in w.index})
                ret = np.log(px(x) / px(e)).fillna(0)
                fd = funding_paid(list(w.index), e, x)
                L.at[i, "gross"] = float((w * ret).sum()); L.at[i, "funding"] = float((w * fd).sum())
                L.at[i, "net"] = L.at[i, "gross"] - COST * r.turnover - L.at[i, "funding"]
    t = last_bar
    if len(L) and (t - pd.Timestamp(L.signal_ts.iloc[-1])) < pd.Timedelta(hours=23):
        print(f"signal exists within 23h of {t}; settle only")
    else:
        fac = factors(C, V)
        u = pit_universe(C, V, TOPN).loc[t].fillna(False)
        z = pd.DataFrame({n: f.loc[t][u] for n, f in fac.items() if FACTORS is None or n in FACTORS})
        z = (z.rank(pct=True) - 0.5); z = z / z.std()
        s = z.mean(axis=1).dropna()
        prev = pd.Series(json.loads(L.base_weights.iloc[-1])) if len(L) else pd.Series(dtype=float)
        allc = s.index.union(prev.index)
        prev = prev.reindex(allc, fill_value=0.0)
        tgt = hysteresis_target(s, prev.reindex(s.index, fill_value=0.0)).reindex(allc, fill_value=0.0)
        w = (1 - LAM) * prev + LAM * tgt
        w[~w.index.isin(s.index)] *= (1 - LAM)
        w = w[w.abs() > 1e-6]
        bt = backtest(top_n=TOPN, only=FACTORS)  # vol estimate from the same factor set
        vol = bt.net.iloc[-30:].std() * np.sqrt(365)
        lev = float(np.clip(VOL_TGT / vol, 0.2, 2.0)) if vol > 0 else 1.0
        prev_lev = float(L.lev.iloc[-1]) if len(L) else 0.0
        tv = float((w * lev).sub(prev * prev_lev, fill_value=0).abs().sum())
        L = pd.concat([L, pd.DataFrame([{"signal_ts": str(t), "base_weights": json.dumps(w.round(5).to_dict()), "lev": round(lev, 3), "turnover": tv,
                                         "gross": np.nan, "funding": np.nan, "net": np.nan}])], ignore_index=True)
        print(f"signal {t}: LONG {list(tgt[tgt > 0].index)} SHORT {list(tgt[tgt < 0].index)} | leverage {lev:.2f} (trailing vol {vol:.0%}) | turnover {tv:.2f}")
    LEDGER.parent.mkdir(exist_ok=True); L.to_csv(LEDGER, index=False)
    s_ = L.dropna(subset=["net"])
    print(f"days {len(L)}, settled {len(s_)}, cum net {s_.net.sum()*1e4:.1f} bps")


main()
