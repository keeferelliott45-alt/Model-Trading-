"""Fake-money simulation of v3 / v4 rules over the last N days with a $10,000 account: daily equity, every position's hold time and P&L."""
import sys, json, warnings
sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from research.v2_backtest import backtest

DAYS, START_USD, VOL_TGT = 180, 10_000.0, 0.20


def simulate(only):
    x = backtest(top_n=30, with_funding=True, only=only)
    W, Cb = x.attrs["weights"], x.attrs["contrib"]
    lev = (VOL_TGT / (x.net.shift(1).rolling(30, min_periods=15).std() * np.sqrt(365))).clip(0.2, 2.0).fillna(1.0)
    x = x.iloc[-DAYS:]; lev = lev.loc[x.index]; W = W.loc[x.index]; Cb = Cb.loc[x.index]
    eq = START_USD * np.exp((x.net * lev).cumsum())
    eq_prev = eq.shift(1).fillna(START_USD)
    # per-coin dollar P&L per day (gross, before cost/funding which are book-level)
    usd = Cb.mul(lev, axis=0).mul(eq_prev, axis=0)
    trades = []
    for c in W.columns:
        sgn = np.sign(W[c].where(W[c].abs() >= 0.02, 0.0))  # held = at least 10% of a full 0.2 slot
        run, start = 0, None
        for i, (t, v) in enumerate(sgn.items()):
            if v != 0 and (start is None or v != run):
                if start is not None:
                    trades.append((c, run, start, prev_t))
                start, run = t, v
            elif v == 0 and start is not None:
                trades.append((c, run, start, prev_t)); start, run = None, 0
            prev_t = t
        if start is not None:
            trades.append((c, run, start, prev_t))
    T = pd.DataFrame([dict(coin=c, side="LONG" if s > 0 else "SHORT", opened=str(a.date()), closed=str(b.date()),
                           days=(b - a).days + 1, pnl_usd=float(usd.loc[a:b, c].sum()),
                           max_weight=float(W.loc[a:b, c].abs().max() * lev.loc[a:b].max())) for c, s, a, b in trades])
    T["still_open"] = T.closed == str(x.index[-1].date())
    dd = float((eq / eq.cummax() - 1).min())
    r = np.log(eq).diff().dropna()
    summ = dict(start=str(x.index[0].date()), end=str(x.index[-1].date()), days=len(x), start_usd=START_USD, end_usd=float(eq.iloc[-1]),
                return_pct=float(eq.iloc[-1] / START_USD - 1) * 100, max_drawdown_pct=dd * 100, sharpe=float(r.mean() / r.std() * np.sqrt(365)),
                up_days_pct=float((r > 0).mean() * 100), costs_usd=float((x.cost * lev * eq_prev).sum()), funding_usd=float(-(x.funding * lev * eq_prev).sum()),
                n_positions=len(T), avg_hold_days=float(T.days.mean()), median_hold_days=float(T.days.median()), win_rate_pct=float((T.pnl_usd > 0).mean() * 100),
                avg_leverage=float(lev.mean()))
    return dict(summary=summ, equity=[[str(t.date()), round(float(v), 2)] for t, v in eq.items()],
                trades=T.sort_values("pnl_usd").round(2).to_dict("records"),
                hold_hist={str(k): int(v) for k, v in T.days.clip(upper=30).value_counts().sort_index().items()})


out = {"v3": simulate(None), "v4": simulate(["lowvol"])}
json.dump(out, open("reports/sim_last180.json", "w"))
for k, v in out.items():
    print(k, {a: (round(b, 2) if isinstance(b, float) else b) for a, b in v["summary"].items()})
    T = pd.DataFrame(v["trades"])
    print("  best:", T.tail(3)[["coin", "side", "opened", "days", "pnl_usd"]].to_dict("records"))
    print("  worst:", T.head(3)[["coin", "side", "opened", "days", "pnl_usd"]].to_dict("records"))
