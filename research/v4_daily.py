"""Pre-declared grid on long-history daily data (dead coins incl.): signal set x neutrality.
Selection window 2018-06..2022-12, holdout 2023-01..2026-11 (not used for choosing)."""
import sys, warnings
sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
import research.v2_daily_backtest as B
from research.portfolio_core import hysteresis_target

P, V, M = B.load()
lc = np.log(P); r = {d: lc - lc.shift(d) for d in (1, 2, 4, 7)}; r1 = lc.diff(); lv = np.log1p(V)
FAC = {"momentum": r[7] - r[1], "reversal": -r[1], "trend": sum(np.sign(r[d]) for d in (1, 2, 4, 7)) / 4,
       "lowvol": -r1.rolling(14, min_periods=10).std(), "illiq": -(lv - lv.rolling(7, min_periods=5).mean()) / lv.rolling(7, min_periods=5).std()}
age = P.notna().cumsum()
cap = M.where((age >= 60) & (V.rolling(7, min_periods=5).median() >= 1e6))
UNI = cap.rank(axis=1, ascending=False) <= 30
FWD = lc.shift(-2) - lc.shift(-1)
mkt = r1.where(UNI.shift(1).fillna(False)).mean(axis=1)  # equal-weight top-30 market return
BETA = r1.rolling(60, min_periods=40).cov(mkt).div(mkt.rolling(60, min_periods=40).var(), axis=0)
SETS = {"5factor": list(FAC), "lowvol+illiq+reversal": ["lowvol", "illiq", "reversal"], "lowvol_only": ["lowvol"]}


def run(fset, beta_neutral, k=5, band=4, lam=0.25, cost=0.0010):
    prev = pd.Series(0.0, index=P.columns); rows = []
    for t in P.index[P.index >= "2018-06-01"]:
        u = UNI.loc[t].fillna(False)
        if u.sum() < 18 or FWD.loc[t].isna().all(): continue
        z = pd.DataFrame({n: FAC[n].loc[t][u] for n in fset}); z = (z.rank(pct=True) - .5); z = z / z.std()
        s = z.mean(axis=1).dropna()
        tgt = hysteresis_target(s, prev.reindex(s.index, fill_value=0.0), k=k, band=band)
        if beta_neutral:
            b = BETA.loc[t].reindex(tgt.index).fillna(1.0).clip(0.2, 3)
            L, S = tgt[tgt > 0], tgt[tgt < 0]
            bl, bs = (L * b[L.index]).sum(), (-S * b[S.index]).sum()
            if bl > 0 and bs > 0:  # scale legs so long beta == short beta, keep gross = 2
                sl, ss = 2 * bs / (bl + bs), 2 * bl / (bl + bs)
                tgt = pd.concat([L * sl, S * ss]).reindex(tgt.index, fill_value=0.0)
        tgt = tgt.reindex(P.columns, fill_value=0.0)
        w = (1 - lam) * prev + lam * tgt
        w[~u.reindex(P.columns, fill_value=False)] *= (1 - lam)
        f = FWD.loc[t]; w[f.isna() & (w != 0)] = 0.0
        tv = float((w - prev).abs().sum()); g = float((w * f.fillna(0)).sum())
        rows.append((t, g - cost * tv, tv)); prev = w
    return pd.DataFrame(rows, columns=["t", "net", "turn"]).set_index("t")


sh = lambda z: z.mean() / z.std() * np.sqrt(365) if len(z) > 20 and z.std() > 0 else np.nan
out = []
for name, fs in SETS.items():
    for bn in (False, True):
        x = run(fs, bn)
        sel, hold = x[x.index < "2023-01-01"].net, x[x.index >= "2023-01-01"].net
        eq = x.net.cumsum(); dd = float((np.exp(eq) / np.exp(eq).cummax() - 1).min())
        yr = x.net.groupby(x.index.year).apply(sh).round(2).to_dict()
        out.append(dict(signal=name, beta_neutral=bn, sharpe_all=sh(x.net), sharpe_select_2018_22=sh(sel), sharpe_holdout_2023_26=sh(hold),
                        net_bps=x.net.mean() * 1e4, turnover=x.turn.mean(), max_dd=dd, pos_years=sum(v > 0 for v in yr.values()), y2021=yr.get(2021), y2023=yr.get(2023)))
        x.to_csv(f"reports/v4_daily_{name}_{'betaN' if bn else 'dollarN'}.csv")
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in out[-1].items()}, flush=True)
pd.DataFrame(out).to_csv("reports/v4_grid.csv", index=False)
print("DONE")
