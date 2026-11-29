"""Daily paper run for spec v2 (factor blend + hysteresis + partial rebalance). Ledger: paper/v2_daily.csv (committed)."""
import sys, json, warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from connectors.collectors import bars
import research.hourly as H
from research.portfolio_core import factor_score, hysteresis_target

LEDGER = ROOT / "paper" / "v2_daily.csv"
COST, LAM, DELAY, HZ = 0.0006, 0.25, 1, 24


def main():
    if "--no-refresh" not in sys.argv:
        bars.run()
    C = pd.DataFrame({Path(f).stem.replace("USDT", ""): pd.read_parquet(f).c for f in bars.OUT.glob("*.parquet")}).sort_index()
    L = pd.read_csv(LEDGER) if LEDGER.exists() else pd.DataFrame(columns=["signal_ts", "weights", "turnover", "gross", "net"])
    last_bar = C.index.max()
    for i, r in L.iterrows():  # settle
        if pd.isna(r.gross):
            e = pd.Timestamp(r.signal_ts) + pd.Timedelta(hours=DELAY); x = e + pd.Timedelta(hours=HZ)
            if x <= last_bar:
                w = pd.Series(json.loads(r.weights))
                px = lambda t: pd.Series({c: C[c].dropna().asof(t) for c in w.index})  # last traded price
                ret = np.log(px(x) / px(e)).fillna(0)
                L.at[i, "gross"] = float((w * ret).sum()); L.at[i, "net"] = L.at[i, "gross"] - COST * r.turnover
    P = H.build(HZ, delay=DELAY, target="demean")
    t = P.date.max()
    if len(L) and (t - pd.Timestamp(L.signal_ts.iloc[-1])) < pd.Timedelta(hours=23):
        print(f"signal exists within 23h of {t}; settle only")
    else:
        s = factor_score(P[P.date == t])
        prev = pd.Series(json.loads(L.weights.iloc[-1])) if len(L) else pd.Series(dtype=float)
        prev = prev.reindex(s.index.union(prev.index), fill_value=0.0)
        tgt = hysteresis_target(s, prev.reindex(s.index, fill_value=0.0)).reindex(prev.index, fill_value=0.0)
        w = (1 - LAM) * prev + LAM * tgt
        w = w[w.abs() > 1e-6]
        tv = float(w.sub(prev, fill_value=0).abs().sum())
        L = pd.concat([L, pd.DataFrame([{"signal_ts": str(t), "weights": json.dumps(w.round(5).to_dict()), "turnover": tv, "gross": np.nan, "net": np.nan}])], ignore_index=True)
        print(f"signal {t}: target LONG {list(tgt[tgt > 0].index)} SHORT {list(tgt[tgt < 0].index)}; turnover {tv:.2f}")
    LEDGER.parent.mkdir(exist_ok=True); L.to_csv(LEDGER, index=False)
    s = L.dropna(subset=["net"])
    print(f"days {len(L)}, settled {len(s)}, cum net {s.net.sum()*1e4:.1f} bps")


main()
