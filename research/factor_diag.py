"""Long-history (2018-2026, dead coins incl.) diagnostics: each factor alone vs the blend, by year; plus market-regime split."""
import sys, warnings
sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
import research.v2_daily_backtest as B

P, V, M = B.load()
lc = np.log(P); r = {d: lc - lc.shift(d) for d in (1, 2, 4, 7)}; r1 = lc.diff(); lv = np.log1p(V)
FAC = {"momentum": r[7] - r[1], "reversal": -r[1], "trend": sum(np.sign(r[d]) for d in (1, 2, 4, 7)) / 4,
       "lowvol": -r1.rolling(14, min_periods=10).std(), "illiq": -(lv - lv.rolling(7, min_periods=5).mean()) / lv.rolling(7, min_periods=5).std()}
age = P.notna().cumsum()
cap = M.where((age >= 60) & (V.rolling(7, min_periods=5).median() >= 1e6))
uni = cap.rank(axis=1, ascending=False) <= 30
fwd = lc.shift(-2) - lc.shift(-1)
dates = P.index[P.index >= "2018-06-01"]
ic = {n: [] for n in list(FAC) + ["blend"]}
for t in dates:
    u = uni.loc[t].fillna(False)
    if u.sum() < 18: continue
    f = fwd.loc[t][u]
    z = pd.DataFrame({n: x.loc[t][u] for n, x in FAC.items()}); z = (z.rank(pct=True) - .5); z = z / z.std()
    z["blend"] = z.mean(axis=1)
    ok = f.notna()
    for n in z: ic[n].append((t, z[n][ok].corr(f[ok], method="spearman")))
IC = pd.DataFrame({n: pd.Series(dict(v)) for n, v in ic.items()})
yr = IC.groupby(IC.index.year).mean().round(3)
print("mean daily IC by year (top-30 universe):"); print(yr.to_string())
print("\nfull-period IC t-stat:"); print((IC.mean() / IC.std() * np.sqrt(len(IC))).round(2).to_string())
print("\nIC correlation:"); print(IC.corr().round(2).to_string())
btc = lc["btc"]; reg = (btc - btc.rolling(200).mean()).reindex(IC.index) > 0
breadth = (r[7].where(uni) > r[7]["btc"].values[:, None] if False else (r[7].where(uni).gt(r[7]["btc"], axis=0)).sum(axis=1) / uni.sum(axis=1)).reindex(IC.index)
print("\nblend IC by regime: BTC>200dma", round(IC.blend[reg].mean(), 4), "| BTC<200dma", round(IC.blend[~reg].mean(), 4))
print("blend IC by alt breadth (share of top-30 beating BTC over 7d): >0.6", round(IC.blend[breadth > .6].mean(), 4), "| 0.4-0.6", round(IC.blend[(breadth >= .4) & (breadth <= .6)].mean(), 4), "| <0.4", round(IC.blend[breadth < .4].mean(), 4))
IC.to_csv("reports/factor_ic_daily_longhistory.csv")
