"""Pre-declared test: cross-asset time-series momentum (Moskowitz-Ooi-Pedersen 2012) on liquid ETFs, unchanged textbook rules.
Signal: sign of 12-month return skipping last month; each asset sized to 10% annual vol (60d EWMA, ex-ante); rebalance monthly;
portfolio averaged across assets; 5 bps per unit turnover. Fake money research only."""
import sys, time, warnings
sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf

ETFS = {"SPY": "US stocks", "QQQ": "Nasdaq", "IWM": "small caps", "EFA": "intl stocks", "EEM": "emerging", "FXI": "China", "TLT": "long bonds",
        "IEF": "7-10y bonds", "HYG": "high yield", "LQD": "IG credit", "GLD": "gold", "SLV": "silver", "USO": "oil", "UNG": "nat gas",
        "DBA": "agriculture", "DBB": "base metals", "VNQ": "real estate", "UUP": "US dollar", "FXE": "euro", "FXY": "yen"}


def get():
    for a in range(4):
        try:
            d = yf.download(list(ETFS), start="2006-01-01", progress=False, auto_adjust=True, threads=False)["Close"]
            if len(d): return d
        except Exception:  # noqa: BLE001
            time.sleep(5 * (a + 1))
    raise RuntimeError("download failed")


def run(cost=0.0005, tgt_vol=0.10):
    C = get().ffill(limit=3)
    r = C.pct_change()
    vol = r.ewm(span=60, min_periods=40).std() * np.sqrt(252)
    me = C.resample("ME").last()
    sig = np.sign(me.shift(1) / me.shift(12) - 1)  # 12-1 month
    w_m = (sig * (tgt_vol / vol.resample("ME").last())).clip(-2, 2)
    n = w_m.notna().sum(axis=1).replace(0, np.nan)
    w_m = w_m.div(n, axis=0)  # equal risk across available assets
    W = w_m.reindex(r.index, method="ffill").shift(1)  # decided at month end, held next month
    gross = (W * r).sum(axis=1)
    turn = W.diff().abs().sum(axis=1)
    net = (gross - cost * turn)[W.notna().any(axis=1)]
    net = net[net.index >= "2008-01-01"]
    return net, W, sig


if __name__ == "__main__":
    net, W, sig = run()
    sh = lambda z: z.mean() / z.std() * np.sqrt(252)
    eq = (1 + net).cumprod(); dd = float((eq / eq.cummax() - 1).min())
    yr = net.groupby(net.index.year).apply(lambda z: (1 + z).prod() - 1)
    half = net.index[len(net) // 2]
    print(f"TSMOM 2008-2026: Sharpe {sh(net):.2f} | 1st half {sh(net[net.index < half]):.2f} 2nd half {sh(net[net.index >= half]):.2f} | ann ret {net.mean()*252*100:.1f}% | ann vol {net.std()*np.sqrt(252)*100:.1f}% | maxDD {dd*100:.1f}% | positive years {(yr>0).sum()}/{len(yr)}")
    print("returns by year %:", (yr * 100).round(1).to_dict())
    spy = yf.download("SPY", start="2008-01-01", progress=False, auto_adjust=True)["Close"].squeeze().pct_change().reindex(net.index).fillna(0)
    print(f"correlation with SPY daily: {net.corr(spy):.2f} | 2008 TSMOM {yr.get(2008,np.nan)*100:.1f}% vs SPY {((1+spy[spy.index.year==2008]).prod()-1)*100:.1f}% | 2022 TSMOM {yr.get(2022,np.nan)*100:.1f}% vs SPY {((1+spy[spy.index.year==2022]).prod()-1)*100:.1f}%")
    last = sig.iloc[-1].dropna()
    print("current trend signals:", {f"{k} ({ETFS[k]})": ("LONG" if v > 0 else "SHORT") for k, v in last.items()})
    net.to_csv("reports/tsmom_daily.csv")
