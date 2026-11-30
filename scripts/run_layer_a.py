"""T4.1: Layer A regime (HMM-2, HMM-3, logistic) through the harness. Run: python3 scripts/run_layer_a.py"""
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
from regime import adapter, evaluate as E  # noqa: E402
from validation.bootstrap import bootstrap_report  # noqa: E402
from validation.dsr import deflated_sharpe, trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402
from validation.report_card import to_markdown  # noqa: E402
from validation.spa import benchmark_60_40, spa_test  # noqa: E402

TRIAL_LOG = ROOT / "prereg" / "TRIAL_LOG.md"
CFGS = ["hmm2", "hmm3", "logit", "logit_prereg"]


def append_trial(best: str, verdict: str, start: str, log=TRIAL_LOG) -> bool:
    """Append ONE row to '## New trials' (idempotent on id A)."""
    lines = Path(log).read_text().splitlines(keepends=True)
    if any(l.startswith("| A |") for l in lines):
        return False
    s0 = next(i for i, l in enumerate(lines) if l.strip().lower().startswith("## new trials"))
    last = s0
    for i in range(s0 + 1, len(lines)):
        if lines[i].startswith("|"):
            last = i
        elif lines[i].strip() and last > s0:
            break
    row = (f"| A | {dt.date.today().isoformat()} | Layer A regime p_t (HMM-2, HMM-3, logistic), scaled vs unscaled 9-name basket | "
           f"daily {start}.. | 3 | {best} | {verdict} | reports/layerA.md |\n")
    lines.insert(last + 1, row)
    Path(log).write_text("".join(lines))
    return True


def append_trial_fix(best: str, verdict: str, log=TRIAL_LOG) -> bool:
    """Append ONE row (id A-fix, D-035) to '## New trials'; idempotent."""
    lines = Path(log).read_text().splitlines(keepends=True)
    if any(l.startswith("| A-fix |") for l in lines):
        return False
    s0 = next(i for i, l in enumerate(lines) if l.strip().lower().startswith("## new trials"))
    last = s0
    for i in range(s0 + 1, len(lines)):
        if lines[i].startswith("|"):
            last = i
        elif lines[i].strip() and last > s0:
            break
    row = (f"| A-fix | {dt.date.today().isoformat()} | Layer A logistic with prereg label (equal-weight 11-asset basket fwd 20d > 0), D-035 | "
           f"daily 2021-05.. | 1 | {best} | {verdict} | reports/layerA.md |\n")
    lines.insert(last + 1, row)
    Path(log).write_text("".join(lines))
    return True


def main():
    t0 = time.time()
    P = E.prepare()
    s = P["sample"]
    print(f"sample {s[0].date()}..{s[-1].date()} rows {len(s)}; t={time.time() - t0:.0f}s", flush=True)
    unscaled = E.books(P, P["Wb"].reindex(s))
    S, pooled, diffs, scaled = [], {}, {}, {}
    for cfg in CFGS:
        sp, p, d, sc = E.run_config(P, cfg, unscaled)
        S.append(sp)
        pooled[cfg], diffs[cfg], scaled[cfg] = p, d, sc
        print(f"{cfg}: {len(sp)} splits done, t={time.time() - t0:.0f}s", flush=True)
    S = pd.concat(S, ignore_index=True)
    med = S.groupby("config").sharpe.median().reindex(CFGS)
    share = S.groupby("config").sharpe.apply(lambda x: float((x > 0).mean())).reindex(CFGS)
    med2 = S.groupby("config").sharpe_costx2.median().reindex(CFGS)
    med3 = S.groupby("config").sharpe_delay1.median().reindex(CFGS)
    pos = S.groupby("config").sharpe.apply(lambda x: int((x > 0).sum())).reindex(CFGS)
    mat = pd.DataFrame({c: diffs[c]["base"] for c in CFGS}).dropna()
    p = pbo_fn(mat)
    N0 = trial_count()
    best = "; ".join(f"{c} {med[c]:.2f}" for c in CFGS)
    n_pass = 0
    rules_all = {}
    for c in CFGS:
        rules_all[c] = {"rule1": bool(med[c] > 0), "rule2": bool(share[c] >= 0.6), "rule3": bool(p["pbo"] <= 0.4),
                        "rule4": bool(med2[c] > 0), "rule5": bool(med3[c] > 0)}
        n_pass += all(rules_all[c].values())
    n_orig = sum(all(rules_all[c].values()) for c in CFGS[:3])
    verdict = f"{n_orig}/3 configs pass rules 1-5 (PBO {p['pbo']:.2f})"
    added = append_trial(f"median split Sharpe of scaled-minus-unscaled: {best}", verdict, str(s[0].date())[:7])
    added_fix = append_trial_fix(f"logit_prereg median split Sharpe {med['logit_prereg']:.2f}",
                                 f"{'pass' if all(rules_all['logit_prereg'].values()) else 'fails'} rules 1-5 (PBO {p['pbo']:.2f}, 4 configs)")
    N = trial_count()
    print(f"A-fix row added={added_fix}; trial log row added={added}; trial_count {N0} -> {N}", flush=True)
    btc, gld = P["bench"]["btc"], P["bench"]["gld"].fillna(0.0)
    b6040 = benchmark_60_40(btc, gld)
    md = ["# Layer A report (regime p_t)", "",
          f"Scaled (basket x p_t) vs unscaled (basket x 1) 9-name inverse-vol basket, daily, sample {s[0].date()}..{s[-1].date()} "
          f"({len(s)} business days), 45 CPCV splits per config (one model per split, D-026), annualisation 252, trial count N = {N}. "
          f"Prereg §4 rules are applied to the daily scaled-minus-unscaled net difference. Date {dt.date.today().isoformat()}.", "",
          f"PBO across the 4 configs (hmm2, hmm3, logit, logit_prereg) (CSCV on the pooled-OOS difference series): {p['pbo']:.3f} ({p['n_combinations']} combos).", ""]
    summary = []
    for c in CFGS:
        net = diffs[c]["base"].dropna()
        card = {"n_splits": int((S.config == c).sum()), "median_split_sharpe": float(med[c]), "share_splits_positive": float(share[c]),
                "pbo": p, "dsr": deflated_sharpe(net, N, periods_per_year=L.PPY),
                "spa": {"0 (scaled-minus-unscaled)": spa_test(net, pd.Series(0.0, index=net.index)),
                        "BTC buy-and-hold (scaled book)": spa_test(scaled[c]["base"], btc),
                        "60/40 BTC/GLD (scaled book)": spa_test(scaled[c]["base"], b6040)},
                "bootstrap": bootstrap_report(net, n_paths=10_000, mean_block=21, periods_per_year=L.PPY),
                "stressed_median_split_sharpe": {"costs_x2": float(med2[c]), "delay_plus_1": float(med3[c])},
                "rules": rules_all[c], "pass_all_rules": all(rules_all[c].values())}
        md.append(to_markdown(card, f"Layer A {c}: scaled minus unscaled"))
        sh = lambda z: float(z.mean() / z.std(ddof=1) * np.sqrt(L.PPY))
        md.append(f"Context: full-sample pooled-OOS Sharpe scaled book {sh(scaled[c]['base']):.2f}, unscaled book {sh(unscaled['base']):.2f}, "
                  f"difference {sh(net):.2f}; positive splits {pos[c]}/45; mean p_t {pooled[c].mean():.2f}.\n")
        summary.append((c, med[c], pos[c], card["dsr"]["dsr"], med2[c], med3[c], card["pass_all_rules"]))
    md += ["Notes: each config's pooled p_t is the average of the p_t of the 9 splits in which a row is a test row; it feeds only the "
           "full-history difference series used for DSR, SPA, bootstrap and PBO (split Sharpes use per-split books). "
           "Purge widths: HMM 1 trading day (3 calendar days), logistic 20 trading days (28 calendar days). "
           "Label for the logistic: compounded 20-day forward return of the 9-name equal-risk basket (D-034) > 0; prereg §2 wording says equal-weight 11-asset basket (D-035: that is the separate config logit_prereg; hmm2/hmm3/logit stay as run on the record, their rule 3 is now judged on the 4-config PBO).",
           "", f"Wall time: {time.time() - t0:.0f}s", ""]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "layerA.md").write_text("\n".join(md))
    S.to_csv(ROOT / "reports" / "layerA_splits.csv", index=False)
    out = ROOT / "data" / "layerAB"
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(pooled).to_parquet(out / "layerA_p.parquet")
    for c in CFGS:
        sig = adapter.to_signals(pooled[c])
        print(f"{c}: adapter rows {len(sig)} (schema A_regime OK)")
    for r in summary:
        print("SUMMARY", r)
    print((ROOT / "reports" / "layerA.md").read_text())


if __name__ == "__main__":
    main()
