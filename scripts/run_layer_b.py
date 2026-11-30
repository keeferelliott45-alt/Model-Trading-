"""T4.2: Layer B trend (basket11 traded, etf20 benchmark) through the harness. Run: python3 scripts/run_layer_b.py"""
import datetime as dt
import os
import sys
import time
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "2")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from connectors import layerab as L  # noqa: E402
from trend import adapter, layer_b as B  # noqa: E402
from validation.bootstrap import bootstrap_report  # noqa: E402
from validation.dsr import deflated_sharpe, trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402
from validation.report_card import to_markdown  # noqa: E402
from validation.spa import benchmark_60_40, spa_test  # noqa: E402

TRIAL_LOG = ROOT / "prereg" / "TRIAL_LOG.md"
CFGS = ["basket11", "etf20"]


def append_trial(best: str, verdict: str, log=TRIAL_LOG) -> bool:
    """Append ONE row to '## New trials' (idempotent on id B)."""
    lines = Path(log).read_text().splitlines(keepends=True)
    if any(l.startswith("| B |") for l in lines):
        return False
    s0 = next(i for i, l in enumerate(lines) if l.strip().lower().startswith("## new trials"))
    last = s0
    for i in range(s0 + 1, len(lines)):
        if lines[i].startswith("|"):
            last = i
        elif lines[i].strip() and last > s0:
            break
    row = (f"| B | {dt.date.today().isoformat()} | Layer B trend 1/3/6/12m, equal vol, weekly + 25% hysteresis; 20-ETF benchmark | "
           f"11-asset basket daily; 20 ETFs | 2 | {best} | {verdict} | reports/layerB.md |\n")
    lines.insert(last + 1, row)
    Path(log).write_text("".join(lines))
    return True


def main():
    t0 = time.time()
    Cf, Vf = L.basket_panel(L.BASKET11)
    names = list(L.BASKET11)
    W, sigw, dates = B.basket_weights(Cf)
    start = dates[0]
    nets = {"basket11": B.run_nets(Cf, Vf, W, names)}
    nets["basket11"] = {k: v[v.index >= start] for k, v in nets["basket11"].items()}
    Ce, Ve, De, sige = B.etf_decision_weights()
    en = list(Ce.columns)
    nets["etf20"] = B.run_nets(Ce, Ve * Ce, De, en, funding=False, hl=())
    nets["etf20"] = {k: v[v.index >= "2008-01-01"] for k, v in nets["etf20"].items()}
    print(f"basket11 {nets['basket11']['base'].index[0].date()}..{nets['basket11']['base'].index[-1].date()} "
          f"etf20 {nets['etf20']['base'].index[0].date()}..{nets['etf20']['base'].index[-1].date()} t={time.time() - t0:.0f}s", flush=True)
    S, bench = [], {}
    allbtc = L.period_returns(Cf[["BTC"]], 1)["BTC"]
    allgld = L.period_returns(Cf[["GLD"]], 1)["GLD"]
    for c in CFGS:
        idx = nets[c]["base"].index
        splits = B.make_splits(idx)
        for key, col in (("base", "sharpe"), ("costs_x2", "sharpe_costx2"), ("delay1", "sharpe_delay1")):
            ss = B.split_sharpes_b(nets[c][key], splits)
            for i, v in enumerate(ss):
                S.append({"config": c, "split": i, "metric": col, "v": v})
        bench[c] = (allbtc.reindex(idx), allgld.reindex(idx).fillna(0.0))
    S = pd.DataFrame(S).pivot_table(index=["config", "split"], columns="metric", values="v").reset_index()
    med = S.groupby("config").sharpe.median().reindex(CFGS)
    share = S.groupby("config").sharpe.apply(lambda x: float((x > 0).mean())).reindex(CFGS)
    npos = S.groupby("config").sharpe.apply(lambda x: int((x > 0).sum())).reindex(CFGS)
    med2 = S.groupby("config").sharpe_costx2.median().reindex(CFGS)
    med3 = S.groupby("config").sharpe_delay1.median().reindex(CFGS)
    mat = pd.DataFrame({c: nets[c]["base"] for c in CFGS}).dropna()
    p = pbo_fn(mat)
    rules_all = {c: {"rule1": bool(med[c] > 0), "rule2": bool(share[c] >= 0.6), "rule3": bool(p["pbo"] <= 0.4),
                     "rule4": bool(med2[c] > 0), "rule5": bool(med3[c] > 0)} for c in CFGS}
    n_pass = sum(all(r.values()) for r in rules_all.values())
    N0 = trial_count()
    best = "; ".join(f"{c} {med[c]:.2f}" for c in CFGS)
    added = append_trial(f"median split Sharpe {best}", f"{n_pass}/2 configs pass rules 1-5 (PBO {p['pbo']:.2f})")
    N = trial_count()
    print(f"trial log row added={added}; trial_count {N0} -> {N}", flush=True)
    md = ["# Layer B report (time-series trend)", "",
          f"`basket11` (11-asset basket, D-034 rules) is the **traded** config; `etf20` (trend/tsmom.py rules unchanged, non-Hyperliquid costs) is the "
          f"benchmark/diversifier. 45 CPCV splits per config (label horizon 6 trading days = 8 calendar days, embargo 30 days), annualisation 252, "
          f"trial count N = {N}. Date {dt.date.today().isoformat()}.", "",
          f"PBO across the 2 configs (CSCV on the common-date daily net series, {len(mat)} days): {p['pbo']:.3f} ({p['n_combinations']} combos).", ""]
    summary = []
    for c in CFGS:
        net = nets[c]["base"].dropna()
        btc, gld = bench[c]
        card = {"n_splits": int((S.config == c).sum()), "median_split_sharpe": float(med[c]), "share_splits_positive": float(share[c]),
                "pbo": p, "dsr": deflated_sharpe(net, N, periods_per_year=L.PPY),
                "spa": {"BTC buy-and-hold": spa_test(net, btc), "60/40 BTC/GLD": spa_test(net, benchmark_60_40(btc, gld))},
                "bootstrap": bootstrap_report(net, n_paths=10_000, mean_block=21, periods_per_year=L.PPY),
                "stressed_median_split_sharpe": {"costs_x2": float(med2[c]), "delay_plus_1": float(med3[c])},
                "rules": rules_all[c], "pass_all_rules": all(rules_all[c].values())}
        tag = " (traded)" if c == "basket11" else " (benchmark/diversifier)"
        md.append(to_markdown(card, f"Layer B {c}{tag}"))
        sh = float(net.mean() / net.std(ddof=1) * np.sqrt(L.PPY))
        md.append(f"Context: sample {net.index[0].date()}..{net.index[-1].date()} ({len(net)} rows), full-sample Sharpe {sh:.2f}, "
                  f"positive splits {npos[c]}/45. SPA benchmark overlap: BTC from {btc.dropna().index[0].date()}.\n")
        summary.append((c, round(float(med[c]), 3), int(npos[c]), round(card["dsr"]["dsr"], 4), round(float(med2[c]), 3), round(float(med3[c]), 3), card["pass_all_rules"]))
    md += ["Notes: split Sharpes are computed on each split's test rows of the single full-history net (no model is fitted, as in Layer D). "
           "etf20 decision weights = tsmom weights placed at the last trading day of each month (decide at close, fill next close). "
           "For etf20, BTC/60-40 benchmarks exist only from 2016 (SPA uses the overlap).", "", f"Wall time: {time.time() - t0:.0f}s", ""]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "layerB.md").write_text("\n".join(md))
    S.to_csv(ROOT / "reports" / "layerB_splits.csv", index=False)
    out = ROOT / "data" / "layerAB"
    out.mkdir(parents=True, exist_ok=True)
    pd.concat({f"{c}_{k}": v for c in CFGS for k, v in nets[c].items()}, axis=1).to_parquet(out / "layerB_nets.parquet")
    sig = adapter.to_signals(sigw)
    print(f"basket11 adapter rows {len(sig)} (schema B_trend OK)")
    for r in summary:
        print("SUMMARY", r)
    print((ROOT / "reports" / "layerB.md").read_text())


if __name__ == "__main__":
    main()
