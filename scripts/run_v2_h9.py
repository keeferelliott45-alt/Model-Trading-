"""V2-H9: competition-model leaderboard on the 9-asset v2 basket, monthly rebalance. Run: python3 scripts/run_v2_h9.py"""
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
import torch  # noqa: E402

torch.set_num_threads(2)

from connectors import layerab as L  # noqa: E402
from stack.leaderboard.run import ORDER, Engine  # noqa: E402
from validation.bootstrap import bootstrap_report  # noqa: E402
from validation.dsr import deflated_sharpe, trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402
from validation.spa import benchmark_60_40, spa_test  # noqa: E402

TRIAL_LOG = ROOT / "prereg" / "TRIAL_LOG.md"
TRIAL_ID = "V2-H9"
LABEL = {"lgbm": "lgbm (G-Research LightGBM)", "mlp": "mlp (DRW MLP)", "gru": "gru (Jane Street GRU, online)",
         "kelly": "kelly (Hull bounded Kelly)", "reversal": "reversal (Hull 4th place)", "trend": "trend (Layer B, monthly)"}


def append_trial(best: str, verdict: str, log=TRIAL_LOG) -> bool:
    """Append ONE row to '## New trials' (idempotent on the id)."""
    lines = Path(log).read_text().splitlines(keepends=True)
    if any(l.startswith(f"| {TRIAL_ID} |") for l in lines):
        return False
    s0 = next(i for i, l in enumerate(lines) if l.strip().lower().startswith("## new trials"))
    last = s0
    for i in range(s0 + 1, len(lines)):
        if lines[i].startswith("|"):
            last = i
        elif lines[i].strip() and last > s0:
            break
    row = (f"| {TRIAL_ID} | {dt.date.today().isoformat()} | Competition-model leaderboard (LightGBM, MLP, GRU+online, bounded Kelly, reversal, "
           f"Layer B trend), monthly rebalance, 1-month target | 9-asset v2 basket daily (BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN) | 6 | "
           f"{best} | {verdict} | reports/v2_h9_leaderboard.md |\n")
    lines.insert(last + 1, row)
    Path(log).write_text("".join(lines))
    return True


def monthly(net: pd.Series, earn_idx: pd.DatetimeIndex) -> pd.Series:
    s = pd.Series(net.to_numpy(float), index=earn_idx[: len(net)]).dropna()
    return (1.0 + s).groupby(s.index.to_period("M")).prod() - 1.0


def max_dd(net: pd.Series) -> float:
    eq = (1.0 + net.dropna()).cumprod().to_numpy()
    return float((eq / np.maximum.accumulate(np.r_[1.0, eq])[1:] - 1.0).min())


def sharpe(x: pd.Series) -> float:
    x = x.dropna()
    return float(x.mean() / x.std(ddof=1) * np.sqrt(L.PPY))


def main():
    t0 = time.time()
    E = Engine()
    print(f"panel {E.C.shape} eval {E.ev[0].date()}..{E.ev[-1].date()} ({len(E.ev)} rows) splits {len(E.splits)}", flush=True)
    res = {}
    for name in ORDER:
        res[name] = E.evaluate(name)
        r = res[name]
        print(f"{name}: median split Sharpe {np.median(r['sharpes']['base']):.3f} t={time.time() - t0:.0f}s", flush=True)
    earn = E.earn_index()
    idx = E.ev
    btc = L.period_returns(E.C[["BTC"]], 1)["BTC"].reindex(idx)
    gld = L.period_returns(E.C[["GLD"]], 1)["GLD"].reindex(idx).fillna(0.0)
    bench60 = benchmark_60_40(btc, gld)
    mat = pd.DataFrame({n: res[n]["series"]["base"] for n in ORDER}).dropna()
    P = pbo_fn(mat)
    rows = {}
    for n in ORDER:
        r = res[n]
        sh = r["sharpes"]
        net = r["series"]["base"].dropna()
        mo = monthly(r["series"]["base"], earn)
        rows[n] = {
            "med": float(np.median(sh["base"])), "npos": int((sh["base"] > 0).sum()),
            "med2": float(np.median(sh["costs_x2"])), "med3": float(np.median(sh["delay1"])),
            "mo_mean": float(mo.mean() * 100), "mo_worst": float(mo.min() * 100), "mdd": max_dd(net) * 100, "mo": mo,
            "net": net, "sr": sharpe(net),
        }
        rows[n]["rules"] = {"rule1 median>0": rows[n]["med"] > 0, "rule2 >=27/45": rows[n]["npos"] >= 27, "rule3 PBO<0.5": P["pbo"] < 0.5,
                            "rule4 costs x2 >0": rows[n]["med2"] > 0, "rule5 +1 day >0": rows[n]["med3"] > 0}
        rows[n]["pass"] = all(rows[n]["rules"].values())
    n_pass = sum(rows[n]["pass"] for n in ORDER)
    best_n = max(ORDER, key=lambda n: rows[n]["med"])
    best = "median split Sharpe " + ", ".join(f"{n} {rows[n]['med']:.2f}" for n in ORDER)
    added = append_trial(best, f"{n_pass}/6 contestants pass rules 1-5 (PBO {P['pbo']:.2f}); best {best_n}; research only (D-037)")
    N = trial_count()
    print(f"trial log row added={added}; trial_count -> {N}", flush=True)
    for n in ORDER:
        rows[n]["dsr"] = deflated_sharpe(rows[n]["net"], N, periods_per_year=L.PPY)
        rows[n]["spa_btc"] = spa_test(rows[n]["net"], btc)["p_consistent"]
        rows[n]["spa_6040"] = spa_test(rows[n]["net"], bench60)["p_consistent"]
        rows[n]["boot"] = bootstrap_report(rows[n]["net"], n_paths=10_000, mean_block=21, periods_per_year=L.PPY)
    bench = {}
    for lab, kind in (("equal-weight basket (monthly rebalanced, same costs)", "ew"), ("60/40 BTC/GLD (monthly rebalanced, same costs)", "6040")):
        net = E.benchmark_net(kind)
        mo = monthly(net, earn)
        bench[lab] = {"sr": sharpe(net), "mo_mean": float(mo.mean() * 100), "mo_worst": float(mo.min() * 100), "mdd": max_dd(net) * 100,
                      "mo": mo, "net": net}
    md = ["# V2-H9 competition-model leaderboard (monthly, 9-asset v2 basket)", "",
          "**Research only. No component has passed validation (D-037); nothing here may be called validated or an edge.** Rules are the v1 section 4 pass "
          "rules; the DSR >= 0.95 gate stays for any 'this works' claim or real capital.", "",
          f"Basket {', '.join(E.names)} (D-038); assets join once they have 252 rows of history (CRWV from {E.C.index[E.ctx.avail[:, 2].argmax()].date()}, "
          f"IREN from {E.C.index[E.ctx.avail[:, 8].argmax()].date()}), no backfill. Evaluation rows {E.ev[0].date()}..{E.ev[-1].date()} ({len(E.ev)} rows). "
          f"Decision at the month-end close, fill at the next close, weights held constant until the next month-end. Target = cross-sectionally demeaned "
          f"21-business-day forward return (fill close to fill close + 21). Costs D-012/D-014/D-038 (Hyperliquid BTC/ETH 9.5 bps + funding + sqrt "
          f"slippage; others 5 bps + slippage; borrow CRWV/IREN 3%/yr, others 0.5%/yr) on a $100k book. CPCV N=10, k=2 = 45 splits, label horizon 31 "
          f"calendar days, embargo 30 days; ML models and Kelly (k, s) are fitted on each split's train rows only. A contestant's OOS series = mean of the "
          f"9 split nets in which each day is a test day. DSR trial count N = {N} (after appending {TRIAL_ID}, 6 configs). Date {dt.date.today().isoformat()}.", "",
          f"PBO over the 6 contestants (CSCV, 16 blocks, {len(mat)} rows): **{P['pbo']:.3f}** ({P['n_combinations']} combos).", "",
          "## Leaderboard (sorted by median CPCV split Sharpe)", "",
          "| contestant | median split Sharpe | splits positive /45 | costs x2 median | +1 day median | mean monthly net % | worst month % | max drawdown % | DSR | SPA p vs BTC | SPA p vs 60/40 |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for n in sorted(ORDER, key=lambda n: -rows[n]["med"]):
        x = rows[n]
        md.append(f"| {LABEL[n]} | {x['med']:.3f} | {x['npos']} | {x['med2']:.3f} | {x['med3']:.3f} | {x['mo_mean']:.2f} | {x['mo_worst']:.2f} | "
                  f"{x['mdd']:.1f} | {x['dsr']['dsr']:.4f} | {x['spa_btc']:.4f} | {x['spa_6040']:.4f} |")
    md += ["", "Benchmarks (full evaluation sample, same execution and cost model; SPA benchmarks themselves are gross BTC buy-and-hold and 0.6 BTC + 0.4 GLD):", "",
           "| benchmark | Sharpe | mean monthly net % | worst month % | max drawdown % |", "|---|---|---|---|---|"]
    for lab, x in bench.items():
        md.append(f"| {lab} | {x['sr']:.2f} | {x['mo_mean']:.2f} | {x['mo_worst']:.2f} | {x['mdd']:.1f} |")
    md += ["", "Contestant full-sample OOS Sharpe (annualised, aggregated series): " + ", ".join(f"{n} {rows[n]['sr']:.2f}" for n in ORDER) + ".", "",
           "## Rules 1-5 (v1 section 4) and verdict", "", "| contestant | " + " | ".join(next(iter(rows.values()))["rules"]) + " | DSR >= 0.95 | verdict |",
           "|---|" + "---|" * (len(next(iter(rows.values()))["rules"]) + 2)]
    for n in ORDER:
        x = rows[n]
        md.append(f"| {n} | " + " | ".join("PASS" if v else "FAIL" for v in x["rules"].values()) +
                  f" | {'PASS' if x['dsr']['dsr'] >= 0.95 else 'FAIL'} | {'PASS (rules 1-5)' if x['pass'] else 'FAIL'} |")
    md += ["", "## Bootstrap (stationary, block 21, 10,000 paths, OOS aggregated series)", "", "| contestant | Sharpe p5 | Sharpe median | max DD median | max DD p95 | P(losing year) |",
           "|---|---|---|---|---|---|"]
    for n in ORDER:
        b = rows[n]["boot"]
        md.append(f"| {n} | {b['sharpe_p5']:.2f} | {b['sharpe_median']:.2f} | {b['maxdd_median']:.3f} | {b['maxdd_p95']:.3f} | {b['p_losing_year']:.3f} |")
    last = sorted(set().union(*[set(rows[n]["mo"].index) for n in ORDER]))[-24:]
    md += ["", "## Per-calendar-month net return % (last 24 months; the final month ends two bars before the last close because of the t+3 window)", "",
           "| month | " + " | ".join(ORDER) + " |", "|---|" + "---|" * len(ORDER)]
    for m in last:
        md.append(f"| {m} | " + " | ".join(f"{rows[n]['mo'].get(m, np.nan) * 100:.2f}" for n in ORDER) + " |")
    kc = getattr(E, "kelly_choice", None)
    md += ["", "## Implementation notes", "",
           "- LightGBM: 300 trees, lr 0.03, 15 leaves, min 100 per leaf, subsample 0.8, colsample 0.7 (fixed before the run; deterministic, 2 threads, seed 0). "
           "MLP: 64-32-16 SiLU, dropout 0.1, AdamW lr 1e-3 wd 1e-4, 50 epochs, batch 512, loss 0.6 MSE + 0.4 (1 - Pearson), seed 0. "
           "GRU: 1 layer hidden 32 + Linear(32,16)-SiLU-Linear(16,3), 63-day windows of the same 27 features, 10 epochs, batch 256, AdamW lr 5e-4 wd 0.01, grad clip 1.0, "
           "loss = main + 0.5 x mean(aux 5d, aux 10d); targets standardised by train std. Online step: one AdamW step (lr 3e-4, wd 0.01, optimizer state persists "
           "within a test run) after each month-end prediction on labels whose 21d window closed strictly before that decision row and not before the previous "
           "month-end, restricted to windows starting inside the test run; each contiguous test run restarts from the base model.",
           "- ML weights: rank-demean predictions, gross 1, scale so sum(|w| x 60d EWMA vol) = 10%. Kelly: equal-weight long basket, per-asset mu (252d mean) and "
           "sigma^2 (63d variance), vol-normalised with the same approximation, smoothing 0.75 new + 0.25 previous; (k, s) chosen on each split's train rows by "
           f"Sharpe over the 4-point grid{'; chosen counts ' + str(kc) if kc else ''}. Reversal: weight proportional to minus the cross-sectional rank of the 21d return, 10% vol, "
           "halved when the book's gross (pre-cost) equity is more than 10% below its trailing-63d peak at the rebalance. Trend: Layer B target_weights evaluated at "
           "month-ends only (no 25% hysteresis band).",
           "- Benchmarks are executed with the same monthly decision/fill convention and costs; the first is equal-weight over the assets available that month, not a "
           "true buy-and-hold.", "", f"Wall time: {time.time() - t0:.0f}s", ""]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "v2_h9_leaderboard.md").write_text("\n".join(md))
    recs = [{"month": str(m), "contestant": n, "net_return": float(v)} for n in ORDER for m, v in rows[n]["mo"].items()]
    pd.DataFrame(recs).to_csv(ROOT / "reports" / "v2_h9_monthly.csv", index=False)
    for n in ORDER:
        x = rows[n]
        print("SUMMARY", n, round(x["med"], 3), x["npos"], round(x["med2"], 3), round(x["med3"], 3), round(x["mo_mean"], 2), round(x["mo_worst"], 2),
              round(x["mdd"], 1), round(x["dsr"]["dsr"], 4), round(x["spa_btc"], 4), round(x["spa_6040"], 4), "PASS" if x["pass"] else "FAIL")
    print((ROOT / "reports" / "v2_h9_leaderboard.md").read_text())


if __name__ == "__main__":
    main()
