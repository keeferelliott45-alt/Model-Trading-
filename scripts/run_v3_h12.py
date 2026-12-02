"""V3-H12: confluence gate (strict, soft) of the H11 quant book with the H10 macro context, 2 x sigma_20d x sqrt(5) stop. Run once: python3 scripts/run_v3_h12.py"""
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
from stack import confluence as X  # noqa: E402
from trend import quant_v3 as Q  # noqa: E402
from validation import weekly_harness as WH  # noqa: E402
from validation.bootstrap import bootstrap_report  # noqa: E402
from validation.dsr import trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402
from validation.spa import spa_test  # noqa: E402

TID = "V3-H12"
CONFIGS = ["strict", "soft"]
DRY = "--dry" in sys.argv  # debugging only: copy of the trial log, report and calls CSV go to the scratchpad, repo files untouched
SCR = Path(os.environ.get("V3_SCRATCH", "/tmp/claude-0/-home-user-model-trading-/528f7fc4-cdee-58c9-97be-469617fecaba/scratchpad"))
LOG = ROOT / "prereg" / "TRIAL_LOG.md"
if DRY:
    SCR.mkdir(parents=True, exist_ok=True)
    LOG = SCR / "TRIAL_LOG_dry_h12.md"
    LOG.write_text((ROOT / "prereg" / "TRIAL_LOG.md").read_text())

EXTRA = [("calls/yr", "calls_yr", "%.1f"), ("hit rate", "hit", "%.3f"), ("mean payoff per call (bps NAV)", "payoff_bps", "%.1f"),
         ("payoff ratio", "payoff_ratio", "%.2f"), ("stop-out rate", "stop_rate", "%.3f")]


def main():
    t0 = time.time()
    H = WH.Harness()
    inp = M.macro_inputs(H.C.index)
    Z = M.veto_inputs(H.C.index)
    vl, vs = Q.veto_flags(Z, H.names)
    P_res = Q.residual_prices(H.C, M.sector_proxies())
    Wq = {"raw": WH.apply_book_rules(Q.quant_weights(H.C, H.C, vl, vs)[0]), "resid": WH.apply_book_rules(Q.quant_weights(H.C, P_res, vl, vs)[0])}
    c_r, why_r = MC.rules_context(inp, H.names)
    W_rules = H.signal_book(c_r)
    sig20 = X.sigma20(H.C)
    print(f"panel {H.C.shape} eval {H.ev[0].date()}..{H.ev[-1].date()} ({len(H.ev)} rows) splits {len(H.splits)}", flush=True)

    # per-split macro (logit) fit on train rows only, and in-split choices on TRAIN rows only
    logit = []
    for i, s in enumerate(H.splits):
        c, why, p = MC.logit_context(inp, H.C, H.avail, H.p0 + s.train_idx)
        logit.append((c, why, H.signal_book(c)))
    print(f"logit fits done t={time.time() - t0:.0f}s", flush=True)
    choice = []
    for i, s in enumerate(H.splits):
        qs = {k: H.train_sharpe(Wq[k], s) for k in Wq}
        ms = {"rules": H.train_sharpe(W_rules, s), "logit": H.train_sharpe(logit[i][2], s)}
        choice.append((max(qs, key=qs.get), max(ms, key=ms.get)))   # ties -> first (raw / rules)

    sim_cache, Wsplit, calls_all = {}, {m: [] for m in CONFIGS}, {m: [] for m in CONFIGS}
    years = 0.0
    for i, s in enumerate(H.splits):
        qk, mk = choice[i]
        c, why = (c_r, why_r) if mk == "rules" else (logit[i][0], logit[i][1])
        years += len(s.test_idx) / WH.L.PPY
        for mode in CONFIGS:
            key = (qk, "rules" if mk == "rules" else i, mode)
            if key not in sim_cache:
                W, calls = X.simulate(Wq[qk], c, why, H.C, sig20, mode, qlabel=qk)
                calls = X.attach_pnl(calls, X.asset_nets(H, W))
                sim_cache[key] = (W, calls)
            W, calls = sim_cache[key]
            Wsplit[mode].append(W)
            rows_te = set(H.p0 + s.test_idx)
            sel = calls[calls.entry_row.isin(rows_te)].copy()
            sel["split"], sel["config"], sel["quant_cfg"], sel["macro_cfg"] = i, mode, qk, mk
            calls_all[mode].append(sel)
        if i % 9 == 0:
            print(f"  split {i + 1}/45 t={time.time() - t0:.0f}s", flush=True)
    # consistency: the per-asset nets add up to the harness net (checked on one simulation)
    k0 = next(iter(sim_cache))
    W0, _ = sim_cache[k0]
    diff = (X.asset_nets(H, W0).sum(axis=1).iloc[H.p0:] - H.nets(W0)["base"]).abs().max()
    assert diff < 1e-10, f"per-asset nets do not add up: {diff}"

    res = {m: H.evaluate(Wsplit[m]) for m in CONFIGS}
    ew = H.ew_net().reindex(H.ev)
    mat = pd.DataFrame({k: res[k]["series"]["base"] for k in CONFIGS}).dropna()
    P = pbo_fn(mat)
    rows = {k: WH.stats_row(res[k], ew) for k in CONFIGS}
    pooled = {}
    for k in CONFIGS:
        pooled[k] = pd.concat(calls_all[k], ignore_index=True)
        rows[k].update(X.call_metrics(pooled[k], years))
        rows[k]["rules"] = WH.rules_1_5(rows[k], P["pbo"])
        rows[k]["pass"] = all(rows[k]["rules"].values())
    npass = sum(rows[k]["pass"] for k in CONFIGS)
    best = "median split Sharpe " + ", ".join(f"{k} {rows[k]['med']:.2f}" for k in CONFIGS)
    added = WH.append_trial(TID, "Confluence gate: H11 quant book held only when it agrees with the H10 macro context (strict, soft), 2 x sigma_20d x sqrt(5) stop; "
                            "quant and macro config chosen inside each split on train rows", "9-asset v2 basket daily (BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN)", 2, best,
                            f"{npass}/2 configs pass rules 1-5 (PBO {P['pbo']:.2f}); research only (D-037)", "reports/v3_h12.md", log=LOG)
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
    ref = {"reference: H11 raw (ungated quant book)": WH.stats_row(H.evaluate(Wq["raw"]), ew), "reference: H11 resid (ungated)": WH.stats_row(H.evaluate(Wq["resid"]), ew),
           "reference: H10 rules (macro book alone)": WH.stats_row(H.evaluate(W_rules), ew)}

    # calls CSV: unique calls across splits, with the number of splits in which the identical call was taken in a test row
    cols = ["config", "asset", "side", "quant_reason", "macro_reason", "entry_date", "exit_date", "exit_reason", "exit_detail", "entry_fill_date", "exit_fill_date",
            "entry_weight", "quant_cfg", "macro_cfg"]
    allc = pd.concat([pooled[k] for k in CONFIGS], ignore_index=True)
    allc["pnl"] = allc["pnl"].round(10)
    allc["side"] = allc["side"].map({1: "long", -1: "short"})
    key = cols + ["pnl"]
    csv = allc.groupby(key, dropna=False).agg(n_splits=("split", "nunique")).reset_index().rename(columns={"pnl": "pnl_after_costs_frac_nav"})
    csv = csv.sort_values(["config", "entry_date", "asset"])
    csv["entry_weight"] = csv["entry_weight"].round(6)
    ordered = ["entry_date", "asset", "side", "quant_reason", "macro_reason", "exit_date", "exit_reason", "pnl_after_costs_frac_nav", "config", "exit_detail",
               "entry_fill_date", "exit_fill_date", "entry_weight", "quant_cfg", "macro_cfg", "n_splits"]
    out_csv = (SCR / "v3_h12_calls.csv") if DRY else (ROOT / "reports" / "v3_h12_calls.csv")
    out_csv.parent.mkdir(exist_ok=True)
    csv[ordered].to_csv(out_csv, index=False)

    exits = {k: pooled[k].groupby(["exit_reason", "exit_detail"]).size() for k in CONFIGS}
    md = ["# V3-H12 confluence gate (strict, soft)", "", f"{WH.HEADER} Rules are the v1 section 4 pass rules; the DSR >= 0.95 gate stays for any 'this works' claim or real capital.", "",
          f"Spec: prereg/PREREG_v3.md (D-046), basket {', '.join(H.names)} (D-038). Inputs: the better H11 quant config (raw or resid) and the better H10 macro config (rules or logit), chosen INSIDE each "
          f"split on that split's train rows only by annualised Sharpe of the standalone base net on the train rows (ties -> raw / rules); the logit is refitted on each split's train rows. "
          f"`strict` holds the quant position only when sign(quant) = c; `soft` holds it unless c = -sign(quant). Gate and stop are evaluated daily at the close, exits fill at the next close. "
          f"Every call carries a stop at 2 x sigma_20d x sqrt(5) from the entry fill price (sigma_20d at the entry decision row); after a stop-out there is no re-entry until the quant sign flips or "
          f"{X.BLOCK_ROWS} rows pass. Evaluation rows {H.ev[0].date()}..{H.ev[-1].date()} ({len(H.ev)} rows). Costs D-012/D-014/D-022, CPCV N=10 k=2 = 45 splits, label horizon 8 days, embargo 30 days. "
          f"DSR trial count N = {N} (after appending {TID}, 2 configs). Date {dt.date.today().isoformat()}.", "",
          f"PBO over the 2 configs (CSCV, 16 blocks, {len(mat)} rows): **{P['pbo']:.3f}** ({P['n_combinations']} combos).", "", "## Results", ""]
    md += WH.table_lines({**rows, **{f"benchmark: {k}": v for k, v in bench.items()}, **ref}, P["pbo"], EXTRA)
    md += ["", "Call metrics are pooled over the 45 splits (calls whose entry decision row is a test row of the split; calls/yr = calls / total test years); P&L per call is after costs, in bps of NAV. "
           "Benchmarks and reference rows: same execution and cost model; DSR/PBO/call metrics not applicable. Reference rows are the ungated books already counted in V3-H10 / V3-H11 (no new trial).", "",
           "| config | Sharpe (full OOS) | SPA p vs BTC | SPA p vs 60/40 | bootstrap Sharpe p5 | max DD median | max DD p95 | P(losing year) | calls pooled |", "|---|---|---|---|---|---|---|---|---|"]
    for k in CONFIGS:
        r, b = rows[k], rows[k]["boot"]
        md.append(f"| {k} | {r['sr']:.2f} | {r['spa_btc']:.4f} | {r['spa_6040']:.4f} | {b['sharpe_p5']:.2f} | {b['maxdd_median']:.3f} | {b['maxdd_p95']:.3f} | {b['p_losing_year']:.3f} | {r['n_calls']} |")
    md += ["", "## Rules 1-5 (v1 section 4) and verdict", "", "| config | " + " | ".join(rows["strict"]["rules"]) + " | DSR >= 0.95 | verdict | reason |",
           "|---|" + "---|" * (len(rows["strict"]["rules"]) + 3)]
    for k in CONFIGS:
        r = rows[k]
        failed = [n for n, v in r["rules"].items() if not v] + ([] if r["dsr"] >= 0.95 else ["DSR<0.95"])
        md.append(f"| {k} | " + " | ".join("PASS" if v else "FAIL" for v in r["rules"].values()) + f" | {'PASS' if r['dsr'] >= 0.95 else 'FAIL'} | "
                  f"{'PASS (rules 1-5)' if r['pass'] else 'FAIL'} | {'all of rules 1-5 met' if r['pass'] else 'failed: ' + ', '.join(failed)} |")
    cq = pd.Series([c[0] for c in choice]).value_counts().to_dict()
    cm = pd.Series([c[1] for c in choice]).value_counts().to_dict()
    md += ["", "## In-split choices (45 splits)", "", f"Quant config chosen: {cq}. Macro config chosen: {cm}.", "", "## Exits by reason (pooled calls)", "", "| config | exit reason | detail | calls |", "|---|---|---|---|"]
    for k in CONFIGS:
        md += [f"| {k} | {a} | {b} | {n} |" for (a, b), n in exits[k].items()]
    md += ["", "## Data gaps (connectors/macro_v3.py; missing input = clause False / context 0, nothing substituted)", ""] + WH.gaps_table()
    md += ["", "## Implementation notes (choices the brief left open)", "",
           "- Config choice inside a split uses the annualised Sharpe of each standalone book's base net on the split's train rows (the spec's 'median split Sharpe' is not defined on a single split's train rows).",
           "- The gate and the stop run daily; the quant weights change only at weekly rebalances. A stop sets the weight to 0 at the decision row of the breach, so the exit fills one close later (1-bar delay), "
           "and the realised loss can exceed the stop distance. Entry price = fill close (t+1); a call opened on the final row has no fill price and cannot be stopped.",
           "- A quant sign flip while the gate allows the new side closes the old call ('signal', 'quant flip') and opens the new one in the same row. Any other signal exit (quant flat, gate closed) stays flat "
           "until the next row where the gate and quant allow a new call. Exit reason 'time' = still open at the last row of the sample (the spec has no holding-period exit).",
           "- Calls CSV (reports/v3_h12_calls.csv): one row per unique call; `entry_date`/`exit_date` are decision dates, fills one trading day later (columns `*_fill_date`). `n_splits` = in how many of the 45 "
           "splits the identical call was taken as a test-row entry. Call P&L = sum over its rows of position x next-bar return minus the asset's fee, slippage, funding and borrow, as a fraction of NAV.",
           f"- Wall time {time.time() - t0:.0f}s.", ""]
    out = (SCR / "v3_h12.md") if DRY else (ROOT / "reports" / "v3_h12.md")
    out.write_text("\n".join(md))
    for k in CONFIGS:
        x = rows[k]
        print("SUMMARY", k, round(x["med"], 3), x["npos"], round(x["med2"], 3), round(x["med3"], 3), round(x["mdd"], 1), round(x["ann"], 2), round(x["dsr"], 4), round(x["corr"], 2),
              round(x["alpha"], 2), "calls/yr", round(x["calls_yr"], 1), "hit", round(x["hit"], 3), "payoff", round(x["payoff_bps"], 1), "ratio", round(x["payoff_ratio"], 2),
              "stop", round(x["stop_rate"], 3), "PASS" if x["pass"] else "FAIL")
    print("PBO", P["pbo"], "choices", cq, cm)


if __name__ == "__main__":
    main()
