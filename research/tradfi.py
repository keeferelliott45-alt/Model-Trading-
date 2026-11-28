"""Same v3/v4 rules, unchanged, on liquid US stocks / ETFs / commodity ETFs (daily, 2016-2026). Fake money research only.
Caveat: fixed list of today's large caps -> survivorship bias (flatters longs)."""
import sys, time, warnings
sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, yfinance as yf
from research.portfolio_core import hysteresis_target

TICKERS = ["MU", "AMD", "AVGO", "CEG", "FCX", "GLD", "SLV", "DLR", "CRWV", "NVDA", "AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "NFLX", "ORCL",
           "INTC", "QCOM", "TXN", "ADBE", "CRM", "JPM", "BAC", "GS", "XOM", "CVX", "COP", "UNH", "JNJ", "PFE", "LLY", "MRK", "KO", "PEP", "WMT",
           "COST", "HD", "DIS", "BA", "CAT", "GE", "SPY", "QQQ", "IWM", "TLT", "HYG", "USO", "UNG", "CPER", "DBA", "EEM", "FXI", "XLE", "XLF", "XLK", "XLU", "VNQ", "SMH"]
COST, LAM, K, BAND = 0.0002, 0.25, 5, 4


def get():
    for a in range(4):
        try:
            d = yf.download(TICKERS, start="2015-01-01", progress=False, auto_adjust=True, threads=False)
            if len(d):
                return d["Close"], d["Volume"]
        except Exception:  # noqa: BLE001
            time.sleep(5 * (a + 1))
    raise RuntimeError("yfinance download failed")


def run(only=None):
    C, V = get()
    lc = np.log(C); r = {d: lc - lc.shift(d) for d in (1, 2, 3, 5)}; r1 = lc.diff(); lv = np.log1p(C * V)
    fac = {"momentum": r[5] - r[1], "reversal": -r[1], "trend": sum(np.sign(r[d]) for d in (1, 2, 3, 5)) / 4,
           "lowvol": -r1.rolling(10, min_periods=7).std(), "illiq": -(lv - lv.rolling(5, min_periods=4).mean()) / lv.rolling(5, min_periods=4).std()}
    age = C.notna().cumsum(); uni = age >= 60
    fwd = lc.shift(-2) - lc.shift(-1)  # signal at close t, enter close t+1, exit close t+2
    prev = pd.Series(0.0, index=C.columns); rows = []
    for t in C.index[C.index >= "2016-01-01"]:
        u = uni.loc[t] & C.loc[t].notna()
        if u.sum() < 2 * (K + BAND) or fwd.loc[t].isna().all(): continue
        z = pd.DataFrame({n: f.loc[t][u] for n, f in fac.items() if only is None or n in only}); z = (z.rank(pct=True) - .5); z = z / z.std()
        s = z.mean(axis=1).dropna()
        tgt = hysteresis_target(s, prev.reindex(s.index, fill_value=0.0), k=K, band=BAND).reindex(C.columns, fill_value=0.0)
        w = (1 - LAM) * prev + LAM * tgt
        tv = float((w - prev).abs().sum()); g = float((w * fwd.loc[t].fillna(0)).sum())
        rows.append((t, g - COST * tv, tv, w[w.abs() > 0.02].round(3).to_dict())); prev = w
    return pd.DataFrame(rows, columns=["t", "net", "turn", "w"]).set_index("t")


if __name__ == "__main__":
    sh = lambda z: z.mean() / z.std() * np.sqrt(252) if len(z) > 20 and z.std() > 0 else np.nan
    out = []
    for name, only in (("5factor", None), ("lowvol_only", ["lowvol"]), ("reversal_only", ["reversal"])):
        x = run(only)
        eq = x.net.cumsum(); dd = float((np.exp(eq) / np.exp(eq).cummax() - 1).min())
        yr = x.net.groupby(x.index.year).apply(sh).round(2).to_dict()
        res = dict(signal=name, days=len(x), sharpe=sh(x.net), ann_ret_pct=x.net.mean() * 252 * 100, max_dd_pct=dd * 100, turnover=x.turn.mean(),
                   pos_years=sum(v > 0 for v in yr.values()), n_years=len(yr), by_year=yr)
        out.append(res); x.drop(columns="w").to_csv(f"reports/tradfi_{name}.csv")
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in res.items()}, flush=True)
        print("   latest positions:", x.w.iloc[-1], flush=True)
    pd.DataFrame(out).to_csv("reports/tradfi_summary.csv", index=False)
