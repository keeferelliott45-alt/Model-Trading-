"""V2-H3 (D-043): Layer A with 10 inputs = 8 frozen + BTC exchange net-flow 7d z-score + BTC MVRV z-score (CoinMetrics community).
Configs hmm2, hmm3, logit (prereg label on the 9-asset v2 basket). Risk-on basket = BASKET_V2 minus GLD, SLV. One run, no tuning.
Research only (D-037). Run: python3 scripts/run_v2_h3.py"""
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
from connectors.coinmetrics import fetch_btc_onchain  # noqa: E402
from regime import evaluate as E  # noqa: E402
from regime import inputs as RI  # noqa: E402
from validation.dsr import deflated_sharpe, trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402

TRIAL_LOG = ROOT / "prereg" / "TRIAL_LOG.md"
CFGS = ["hmm2", "hmm3", "logit"]
RISK_ON = [n for n in L.BASKET_V2 if n not in ("GLD", "SLV")]
HEADER = "Research only. No component has passed validation (D-037)."


def append_trial(best: str, verdict: str, start: str, log=TRIAL_LOG) -> bool:
    """Append ONE row to '## New trials' (idempotent on id V2-H3)."""
    lines = Path(log).read_text().splitlines(keepends=True)
    if any(l.startswith("| V2-H3 |") for l in lines):
        return False
    s0 = next(i for i, l in enumerate(lines) if l.strip().lower().startswith("## new trials"))
    last = s0
    for i in range(s0 + 1, len(lines)):
        if lines[i].startswith("|"):
            last = i
        elif lines[i].strip() and last > s0:
            break
    row = (f"| V2-H3 | {dt.date.today().isoformat()} | On-chain block for Layer A: 8 frozen inputs + BTC exchange net-flow 7d z-score + BTC MVRV z-score "
           f"(CoinMetrics community), HMM-2, HMM-3, logistic (prereg label, 9-asset v2 basket), scaled vs unscaled 7-name risk-on basket | "
           f"daily {start}.. | 3 | {best} | {verdict}; research only (D-037) | reports/v2_h3.md |\n")
    lines.insert(last + 1, row)
    Path(log).write_text("".join(lines))
    return True


def main():
    t0 = time.time()
    cm = fetch_btc_onchain()
    idx = pd.bdate_range(cm.index.min(), cm.index.max())
    # build on the same business-day index as the price panel; prepare() reindexes extra_inputs onto it
    Cfull, _ = L.basket_panel(L.BASKET_V2)
    oc = RI.build_onchain_inputs(cm["FlowInExNtv"], cm["FlowOutExNtv"], cm["CapMVRVCur"], Cfull.index, lag=1)
    P = E.prepare(names=RISK_ON, universe=L.BASKET_V2, label_names=L.BASKET_V2, extra_inputs=oc)
    s = P["sample"]
    base8 = P["X"][RI.INPUT_NAMES]
    starts = {c: str(P["X"][c].first_valid_index().date()) for c in P["X"].columns}
    starts_oc = {c: str(oc[c].first_valid_index().date()) for c in RI.ONCHAIN_NAMES}
    print(f"sample {s[0].date()}..{s[-1].date()} rows {len(s)}; onchain starts {starts_oc}; 8-input start {base8.dropna().index[0].date()}; t={time.time() - t0:.0f}s", flush=True)
    unscaled = E.books(P, P["Wb"].reindex(s))
    S, pooled, diffs, scaled = [], {}, {}, {}
    for cfg in CFGS:
        sp, p, d, sc = E.run_config(P, cfg, unscaled, label_key="label_prereg")
        S.append(sp)
        pooled[cfg], diffs[cfg], scaled[cfg] = p, d, sc
        print(f"{cfg}: {len(sp)} splits done, t={time.time() - t0:.0f}s", flush=True)
    S = pd.concat(S, ignore_index=True)
    g = S.groupby("config")
    med, med2, med3 = (g[k].median().reindex(CFGS) for k in ("sharpe", "sharpe_costx2", "sharpe_delay1"))
    pos = g.sharpe.apply(lambda x: int((x > 0).sum())).reindex(CFGS)
    nsp = g.sharpe.size().reindex(CFGS)
    mat = pd.DataFrame({c: diffs[c]["base"] for c in CFGS}).dropna()
    pb = pbo_fn(mat)
    rules = {}
    for c in CFGS:
        rules[c] = {"median>0": bool(med[c] > 0), ">=27/45 positive": bool(pos[c] >= 27), "PBO<0.5": bool(pb["pbo"] < 0.5),
                    "costs x2 median>0": bool(med2[c] > 0), "+1 day median>0": bool(med3[c] > 0)}
    passed = {c: all(rules[c].values()) for c in CFGS}
    best = "; ".join(f"{c} {med[c]:.2f}" for c in CFGS)
    verdict = f"{sum(passed.values())}/3 configs pass v1 section 4 rules (PBO {pb['pbo']:.2f})"
    n0 = trial_count()
    added = append_trial(f"median split Sharpe of scaled-minus-unscaled: {best}", verdict, str(s[0].date())[:7])
    N = trial_count()
    print(f"trial row added={added}; trial_count {n0} -> {N}", flush=True)  # row is appended BEFORE the report is written

    dsr = {c: deflated_sharpe(diffs[c]["base"].dropna(), N, periods_per_year=L.PPY) for c in CFGS}
    sh = lambda z: float(z.mean() / z.std(ddof=1) * np.sqrt(L.PPY))
    md = [f"# V2-H3: on-chain block for Layer A", "", HEADER, "",
          f"Layer A regime p_t with 10 inputs: the 8 frozen inputs plus `btc_netflow_z7` (BTC exchange inflow minus outflow, native units, trailing 7 calendar days, "
          f"252-day z-score, expanding until 252, min 30) and `btc_mvrv_z` (CoinMetrics `CapMVRVCur`, 252-day z-score). Both from the CoinMetrics community API "
          f"(`FlowInExNtv`, `FlowOutExNtv`, `CapMVRVCur`, asset btc, 1d, no key), lagged 1 business day like the other inputs. Everything else as v1 Layer A "
          f"(`reports/layerA.md`): filtered forward-only HMM, per-split standardisation on train rows, CPCV N=10 k=2 (45 splits), v1 label horizon and embargo "
          f"(HMM 3 calendar-day purge, logistic 28), v1 costs, stress = costs x2 and +1 day. Logistic label = prereg label (D-035 form): equal-weight 9-asset v2 basket "
          f"({', '.join(L.BASKET_V2)}) compounded forward 20-day return > 0. Risk-on basket scaled = {', '.join(RISK_ON)} (inverse 60-day vol, exposure 1). "
          f"Trial count N = {N} (1,199 + later trials incl. these 3). Date {dt.date.today().isoformat()}.", "",
          "## Data availability and sample", "",
          "Both on-chain metrics are returned on the community tier (checked before the run): FlowInExNtv, FlowOutExNtv, CapMVRVCur, daily from 2016-01-01 (requested start).", "",
          "| input | first valid value (after lag and z-score warm-up) |", "|---|---|"]
    md += [f"| {c} | {starts_oc[c]} |" for c in RI.ONCHAIN_NAMES]
    md += [f"| 8 frozen inputs (all valid) | {base8.dropna().index[0].date()} |", f"| sample start (all 10 inputs) | {s[0].date()} |",
           f"| sample end | {s[-1].date()} ({len(s)} business days) |", "",
           "## Results (scaled minus unscaled, per config)", "",
           "| config | median split Sharpe | positive /45 | costs x2 median | +1 day median | DSR (N=%d) | pooled diff Sharpe | rules 1-5 | verdict |" % N,
           "|---|---|---|---|---|---|---|---|---|"]
    for c in CFGS:
        fails = [k for k, v in rules[c].items() if not v]
        md.append(f"| {c} | {med[c]:.3f} | {pos[c]}/{nsp[c]} | {med2[c]:.3f} | {med3[c]:.3f} | {dsr[c]['dsr']:.3f} | {sh(diffs[c]['base'].dropna()):.2f} | "
                  f"{'all pass' if not fails else 'fails: ' + ', '.join(fails)} | {'PASS' if passed[c] else 'FAIL'} |")
    md += ["", f"PBO over the 3 configs (CSCV on pooled-OOS scaled-minus-unscaled series): {pb['pbo']:.3f} ({pb['n_combinations']} combos). "
           "Pass rule used here (brief): median > 0, >= 27/45 positive, PBO < 0.5, survives costs x2 and +1 day. The harness report card (v1 section 4 rule 3) uses PBO <= 0.4. "
           f"DSR >= 0.95 is the separate gate: {', '.join(f'{c} {dsr[c]['dsr']:.3f}' for c in CFGS)}.", "",
           "## Context", "",
           "| config | scaled-book pooled Sharpe | unscaled-book pooled Sharpe | mean p_t |", "|---|---|---|---|"]
    for c in CFGS:
        md.append(f"| {c} | {sh(scaled[c]['base']):.2f} | {sh(unscaled['base']):.2f} | {pooled[c].mean():.2f} |")
    md += ["", "v1 comparison (reports/layerA.md, 9-name v1 basket, 8 inputs, different basket and sample so not like for like): hmm2 -0.80, hmm3 -0.87, logit -0.83, logit_prereg -0.88 median split Sharpe.", "",
           "## Caveats", "",
           "- CoinMetrics community values are as served today, not point-in-time vintages; the flow series carry status `flash` and may have been revised after first publication. The 1-business-day lag is the only publication-lag control.",
           "- The sample is set by the 8 frozen inputs (DVOL starts 2021); the on-chain z-scores are valid from 2016, so they do not shorten it. About 5.5 years, so CPCV test splits overlap heavily.",
           "- Flow in native BTC units is not scale-adjusted beyond the 252-day z-score.",
           "- Nothing here is validated (D-037). The paper track and this report detect breakage and rank ideas only.", "",
           f"Wall time: {time.time() - t0:.0f}s", ""]
    (ROOT / "reports" / "v2_h3.md").write_text("\n".join(md))
    S.to_csv(ROOT / "reports" / "v2_h3_splits.csv", index=False)
    print((ROOT / "reports" / "v2_h3.md").read_text())


if __name__ == "__main__":
    main()
