"""E14: turnover-aware portfolio construction on E13 component scores (daily rebalance, 24h fwd from t+1, 6bps/turnover).
Methods: top/bottom-k (baseline), score-weighted, EMA-smoothed scores, hysteresis band, partial rebalance."""
import sys
import warnings

sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

COST, K = 0.0006, 5
D = pd.read_parquet("cache/e13_components.parquet")
SIGNALS = ["blend_equal", "blend_factors_only", "lgbm", "f_lowvol"]


def target_weights(s: pd.Series, method: str, prev: pd.Series, k: int = K, band: int = 4) -> pd.Series:
    s = s.dropna()
    w = pd.Series(0.0, index=s.index)
    if method == "score":
        z = s - s.mean()
        return z / z.abs().sum() if z.abs().sum() > 0 else w
    r = s.rank(ascending=False)
    if method == "hysteresis":  # keep existing names until they fall outside top/bottom (k+band)
        n = len(s)
        keep_long = [c for c in prev[prev > 0].index if c in r.index and r[c] <= k + band]
        keep_short = [c for c in prev[prev < 0].index if c in r.index and r[c] > n - k - band]
        longs = keep_long + [c for c in r.sort_values().index if c not in keep_long and c not in keep_short][: max(k - len(keep_long), 0)]
        shorts = keep_short + [c for c in r.sort_values(ascending=False).index if c not in longs and c not in keep_short][: max(k - len(keep_short), 0)]
        w[longs[:k]] = 1 / k
        w[shorts[:k]] = -1 / k
        return w
    w[r.nsmallest(k).index] = 1 / k
    w[r.nlargest(k).index] = -1 / k
    return w


def run(sig: str, method: str, ema: int = 1, lam: float = 1.0) -> dict:
    S = D.pivot(index="date", columns="coin", values=sig)
    F = D.pivot(index="date", columns="coin", values="fwd")
    if ema > 1:
        S = S.ewm(span=ema, min_periods=1).mean()
    prev = pd.Series(0.0, index=S.columns)
    out = []
    for dt in S.index:
        tgt = target_weights(S.loc[dt], "hysteresis" if method == "hysteresis" else ("score" if method == "score" else "topk"), prev)
        tgt = tgt.reindex(S.columns, fill_value=0.0)
        w = (1 - lam) * prev + lam * tgt
        tv = (w - prev).abs().sum()
        f = F.loc[dt].fillna(0.0)
        out.append((dt, float((w * f).sum()) - COST * tv, tv))
        prev = w
    x = pd.DataFrame(out, columns=["dt", "net", "turn"]).set_index("dt")
    half = x.index[len(x) // 2]
    sh = lambda z: z.mean() / z.std() * np.sqrt(365) if z.std() > 0 else np.nan
    return dict(signal=sig, method=method, ema=ema, lam=lam, net_bps=x.net.mean() * 1e4, turnover=x.turn.mean(), sharpe=sh(x.net),
                sharpe_h1=sh(x.net[x.index < half]), sharpe_h2=sh(x.net[x.index >= half]), maxdd=float((x.net.cumsum() - x.net.cumsum().cummax()).min()))


rows = []
for sig in SIGNALS:
    for method in ("topk", "score", "hysteresis"):
        for ema in (1, 3, 7):
            for lam in (1.0, 0.5, 0.25):
                rows.append(run(sig, method, ema, lam))
R = pd.DataFrame(rows)
R["min_half"] = R[["sharpe_h1", "sharpe_h2"]].min(axis=1)
R.to_csv("reports/e14_portfolio.csv", index=False)
pd.set_option("display.width", 220)
print(f"{len(R)} configs; baseline (topk, ema1, lam1):")
print(R[(R.method == "topk") & (R.ema == 1) & (R.lam == 1.0)].round(3).to_string(index=False))
print("\nmost robust (ranked by worse-half Sharpe):")
print(R.sort_values("min_half", ascending=False).head(12).round(3).to_string(index=False))
print("\nmedian Sharpe by signal / method:")
print(R.groupby(["signal", "method"]).sharpe.median().unstack().round(2).to_string())
