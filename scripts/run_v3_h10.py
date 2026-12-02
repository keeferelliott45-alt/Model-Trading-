"""V3-H10: macro context layer (rules, logit) tested standalone: book holds c x 10%-vol weights, rebalanced weekly. Run once: python3 scripts/run_v3_h10.py"""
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

from connectors import macro_v3 as M  # noqa: E402
from regime import macro_context as MC  # noqa: E402
from validation import weekly_harness as WH  # noqa: E402
from validation.bootstrap import bootstrap_report  # noqa: E402
from validation.dsr import trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402
from validation.spa import spa_test  # noqa: E402

TID = "V3-H10"
DRY = "--dry" in sys.argv  # debugging only: copy of the trial log and the report go to the scratchpad, repo files untouched
SCR = Path(os.environ.get("V3_SCRATCH", "/tmp/claude-0/-home-user-model-trading-/528f7fc4-cdee-58c9-97be-469617fecaba/scratchpad"))
LOG = ROOT / "prereg" / "TRIAL_LOG.md"
if DRY:
    SCR.mkdir(parents=True, exist_ok=True)
    LOG = SCR / "TRIAL_LOG_dry.md"
    LOG.write_text((ROOT / "prereg" / "TRIAL_LOG.md").read_text())
CONFIGS = ["rules", "logit"]


def main():
    t0 = time.time()
    H = WH.Harness()
    inp = M.macro_inputs(H.C.index)
    print(f"panel {H.C.shape} eval {H.ev[0].date()}..{H.ev[-1].date()} ({len(H.ev)} rows) splits {len(H.splits)}", flush=True)
    res, ctxs = {}, {}
    c_r, why_r = MC.rules_context(inp, H.names)
    res["rules"] = H.evaluate(H.signal_book(c_r))
    ctxs["rules"] = c_r
    Ws, cl = [], []
    for i, s in enumerate(H.splits):
        c, why, p = MC.logit_context(inp, H.C, H.avail, H.p0 + s.train_idx)
        Ws.append(H.signal_book(c))
        cl.append(c.iloc[H.p0 + s.test_idx])
        if i % 9 == 0:
            print(f"  logit split {i + 1}/45 t={time.time() - t0:.0f}s", flush=True)
    res["logit"] = H.evaluate(Ws)
    ew = H.ew_net().reindex(H.ev)
    mat = pd.DataFrame({k: res[k]["series"]["base"] for k in CONFIGS}).dropna()
    P = pbo_fn(mat)
    rows = {k: WH.stats_row(res[k], ew) for k in CONFIGS}
    for k in CONFIGS:
        rows[k]["rules"] = WH.rules_1_5(rows[k], P["pbo"])
        rows[k]["pass"] = all(rows[k]["rules"].values())
    npass = sum(rows[k]["pass"] for k in CONFIGS)
    best = "median split Sharpe " + ", ".join(f"{k} {rows[k]['med']:.2f}" for k in CONFIGS)
    added = WH.append_trial(TID, "Macro context layer: rules (GPR/EPU/VIX/DFII10/DXY/FOMC) and logit with event flags, c x 10%-vol weekly book standalone",
                            "9-asset v2 basket daily (BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN)", 2, best,
                            f"{npass}/2 configs pass rules 1-5 (PBO {P['pbo']:.2f}); research only (D-037)", "reports/v3_h10.md", log=LOG)
    N = WH.n_through(TID, LOG)
    print(f"trial row added={added}; trial_count -> {N}", flush=True)
    btc, gld = H.btc_gld()
    b60 = btc * 0.6 + gld * 0.4
    for k in CONFIGS:
        r = rows[k]
        r["dsr"] = WH.deflated_sharpe(r["net"], N, periods_per_year=WH.L.PPY)["dsr"]
        r["spa_btc"] = spa_test(r["net"], btc)["p_consistent"]
        r["spa_6040"] = spa_test(r["net"], b60)["p_consistent"]
        r["boot"] = bootstrap_report(r["net"], n_paths=5_000, mean_block=21, periods_per_year=WH.L.PPY)
    bench = {}
    for lab, W in H.benchmark_weights().items():
        bench[lab] = WH.stats_row(H.evaluate(W), ew)
    # context diagnostics: share of rows with c = +1 / 0 / -1 per asset, rules config, over evaluation rows
    cr = c_r.iloc[H.p0:H.p0 + len(H.ev)][H.avail.iloc[H.p0:H.p0 + len(H.ev)]]
    diag = pd.DataFrame({a: [(cr[a] == v).sum() / max(cr[a].notna().sum(), 1) * 100 for v in (1, 0, -1)] for a in H.names}, index=["+1 %", "0 %", "-1 %"]).T
    cl_all = pd.concat(cl)
    diag_l = pd.DataFrame({a: [(cl_all[a] == v).mean() * 100 for v in (1, 0, -1)] for a in H.names}, index=["+1 %", "0 %", "-1 %"]).T

    md = [f"# V3-H10 macro context layer (rules, logit), standalone weekly book", "", f"{WH.HEADER} Rules are the v1 section 4 pass rules; the DSR >= 0.95 gate stays for any 'this works' claim or real capital.", "",
          f"Spec: prereg/PREREG_v3.md (D-046), basket {', '.join(H.names)} (D-038); an asset joins after its Layer B availability (252 + 5 rows of history), no backfill. Evaluation rows "
          f"{H.ev[0].date()}..{H.ev[-1].date()} ({len(H.ev)} rows). Book = c x 10%-vol weights (c x 0.10 / EWMA vol / N available), decided at the last row of each week, filled "
          f"at the next close, held to the next week; no hysteresis; D-041 short cap (5% of gross per short) and D-040 per-side gross <= 0.5 applied. Costs D-012/D-014/D-022 "
          f"(Hyperliquid BTC/ETH 9.5 bps + funding; others 5 bps + sqrt slippage; borrow CRWV/IREN 3%, others 0.5%) on $100k. CPCV N=10, k=2 = 45 splits, label horizon 8 days, "
          f"embargo 30 days. `rules` has no fitted parameters (same book in every split); `logit` is refitted on each split's train rows only. A config's OOS series = mean of the 9 "
          f"split nets in which each day is a test day. DSR trial count N = {N} (after appending {TID}, 2 configs). Date {dt.date.today().isoformat()}.", "",
          f"PBO over the 2 configs (CSCV, 16 blocks, {len(mat)} rows): **{P['pbo']:.3f}** ({P['n_combinations']} combos).", "", "## Results", ""]
    md += WH.table_lines({**rows, **{f"benchmark: {k}": v for k, v in bench.items()}}, P["pbo"])
    md += ["", "Benchmarks: same execution and cost model; DSR/PBO not applicable. SPA benchmarks are gross BTC buy-and-hold and 0.6 BTC + 0.4 GLD.", "",
           "| config | Sharpe (full OOS) | SPA p vs BTC | SPA p vs 60/40 | bootstrap Sharpe p5 | max DD median | max DD p95 | P(losing year) |", "|---|---|---|---|---|---|---|---|"]
    for k in CONFIGS:
        r, b = rows[k], rows[k]["boot"]
        md.append(f"| {k} | {r['sr']:.2f} | {r['spa_btc']:.4f} | {r['spa_6040']:.4f} | {b['sharpe_p5']:.2f} | {b['maxdd_median']:.3f} | {b['maxdd_p95']:.3f} | {b['p_losing_year']:.3f} |")
    md += ["", "## Rules 1-5 (v1 section 4) and verdict", "", "| config | " + " | ".join(rows["rules"]["rules"]) + " | DSR >= 0.95 | verdict | reason |",
           "|---|" + "---|" * (len(rows["rules"]["rules"]) + 3)]
    for k in CONFIGS:
        r = rows[k]
        failed = [n for n, v in r["rules"].items() if not v] + ([] if r["dsr"] >= 0.95 else ["DSR<0.95"])
        md.append(f"| {k} | " + " | ".join("PASS" if v else "FAIL" for v in r["rules"].values()) + f" | {'PASS' if r['dsr'] >= 0.95 else 'FAIL'} | "
                  f"{'PASS (rules 1-5)' if r['pass'] else 'FAIL'} | {'all of rules 1-5 met' if r['pass'] else 'failed: ' + ', '.join(failed)} |")
    md += ["", "## Context frequency (evaluation rows with the asset available)", "", "`rules`:", "", "| asset | +1 % | 0 % | -1 % |", "|---|---|---|---|"]
    md += [f"| {a} | {diag.loc[a, '+1 %']:.1f} | {diag.loc[a, '0 %']:.1f} | {diag.loc[a, '-1 %']:.1f} |" for a in diag.index]
    md += ["", "`logit` (pooled over the test rows of all 45 splits):", "", "| asset | +1 % | 0 % | -1 % |", "|---|---|---|---|"]
    md += [f"| {a} | {diag_l.loc[a, '+1 %']:.1f} | {diag_l.loc[a, '0 %']:.1f} | {diag_l.loc[a, '-1 %']:.1f} |" for a in diag_l.index]
    md += ["", "## Data gaps (connectors/macro_v3.py; missing input = clause False / context 0, nothing substituted)", ""] + WH.gaps_table()
    md += ["", "## Implementation notes (choices the brief left open)", "",
           "- Knowledge-date lags: GPR +1 business day (file is re-estimated; NOT point-in-time, disclosed), EPU +2, VIX/DFII10/DXY +1 (layerab.LAGS/REGISTRY values). z-scores via regime.inputs.zscore(252, min 30).",
           "- Event flags are attached to the decision row whose held bar (close t+1 -> close t+2) ends on the event day: for a Wednesday decision the flagged row is the Monday. "
           "The registered 'day before an FOMC decision' is read as 'the 24 hours before the announcement are held', which under the 1-bar delay needs the row two bars earlier. "
           "Under `rules` the pre-FOMC clause applies to AMD, AVGO, CEG, CRWV, IREN only (equities), and because the book rebalances weekly it only matters when a flagged row is a "
           "week-end row (Friday); FOMC decisions fall Tue/Wed, so it almost never fires in the weekly book.",
           "- Standalone H10 book rebalances weekly as registered. `logit` pools each asset group's (row, asset) pairs; all assets of a group share the same features, so they share p.",
           "- Logit: sklearn LogisticRegression C=1.0, features standardised on train rows, NaN -> 0; target C[t+6]/C[t+1]-1 > 0.",
           f"- Wall time {time.time() - t0:.0f}s.", ""]
    out = (SCR / "v3_h10.md") if DRY else (ROOT / "reports" / "v3_h10.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(md))
    for k in CONFIGS:
        x = rows[k]
        print("SUMMARY", k, round(x["med"], 3), x["npos"], round(x["med2"], 3), round(x["med3"], 3), round(x["mdd"], 1), round(x["ann"], 2), round(x["dsr"], 4),
              round(x["corr"], 2), round(x["alpha"], 2), "PASS" if x["pass"] else "FAIL", x["rules"])
    print("PBO", P["pbo"])


if __name__ == "__main__":
    main()
