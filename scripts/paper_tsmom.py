"""FAKE-money paper track v5: cross-asset trend following on 20 ETFs (textbook TSMOM, see research/tsmom.py).
Weights are set at each month end and held; each run marks the fake $10,000 book to market with daily closes."""
import sys, json, warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from research.tsmom import run, ETFS

LEDGER = ROOT / "paper" / "v5_tsmom_daily.csv"
START = "2026-11-28"


def main():
    net, W, sig = run()
    live = net[net.index >= START]
    eq = 10_000 * (1 + live).cumprod()
    L = pd.DataFrame({"date": live.index.strftime("%Y-%m-%d"), "net": live.values, "equity_usd": eq.values.round(2)})
    L.to_csv(LEDGER, index=False)
    w = W.iloc[-1].dropna()
    pos = {f"{k} ({ETFS[k]})": round(float(v), 4) for k, v in w.sort_values().items()}
    (ROOT / "paper" / "v5_tsmom_positions.json").write_text(json.dumps({"as_of": str(W.index[-1].date()), "weights": pos}, indent=1))
    print(f"v5 TSMOM fake book: {len(L)} days since {START}, equity ${eq.iloc[-1] if len(eq) else 10000:,.2f}")
    print("current weights (fraction of book):", pos)


main()
