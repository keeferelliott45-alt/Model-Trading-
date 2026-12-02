"""V3-H11: quant layer = Layer B trend + positioning veto, configs raw and resid. Run once: python3 scripts/run_v3_h11.py"""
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
from trend import layer_b as B  # noqa: E402
from trend import quant_v3 as Q  # noqa: E402
from validation import weekly_harness as WH  # noqa: E402
from validation.bootstrap import bootstrap_report  # noqa: E402
from validation.dsr import trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402
from validation.spa import spa_test  # noqa: E402

TID = "V3-H11"
DRY = "--dry" in sys.argv  # debugging only: copy of the trial log and the report go to the scratchpad, repo files untouched
SCR = Path(os.environ.get("V3_SCRATCH", "/tmp/claude-0/-home-user-model-trading-/528f7fc4-cdee-58c9-97be-469617fecaba/scratchpad"))
LOG = ROOT / "prereg" / "TRIAL_LOG.md"
if DRY:
    SCR.mkdir(parents=True, exist_ok=True)
    LOG = SCR / "TRIAL_LOG_dry_h11.md"
    LOG.write_text((ROOT / "prereg" / "TRIAL_LOG.md").read_text())
CONFIGS = ["raw", "resid"]


def main():
    t0 = time.time()
    H = WH.Harness()
    Z = M.veto_inputs(H.C.index)
    vl, vs = Q.veto_flags(Z, H.names)
    prox = M.sector_proxies()
    P_res = Q.residual_prices(H.C, prox)
    print(f"panel {H.C.shape} eval {H.ev[0].date()}..{H.ev[-1].date()} ({len(H.ev)} rows) splits {len(H.splits)}", flush=True)
    Wraw, st_raw = Q.quant_weights(H.C, H.C, vl, vs)
    Wres, st_res = Q.quant_weights(H.C, P_res, vl, vs)
    Wraw_nv, _ = Q.quant_weights(H.C, H.C)
    Wres_nv, _ = Q.quant_weights(H.C, P_res)
    res = {"raw": H.evaluate(WH.apply_book_rules(Wraw)), "resid": H.evaluate(WH.apply_book_rules(Wres))}
    stats_ = {"raw": st_raw, "resid": st_res}
    ew = H.ew_net().reindex(H.ev)
    mat = pd.DataFrame({k: res[k]["series"]["base"] for k in CONFIGS}).dropna()
    P = pbo_fn(mat)
    rows = {k: WH.stats_row(res[k], ew) for k in CONFIGS}
    for k in CONFIGS:
        rows[k]["rules"] = WH.rules_1_5(rows[k], P["pbo"])
        rows[k]["pass"] = all(rows[k]["rules"].values())
    npass = sum(rows[k]["pass"] for k in CONFIGS)
    best = "median split Sharpe " + ", ".join(f"{k} {rows[k]['med']:.2f}" for k in CONFIGS)
    added = WH.append_trial(TID, "Quant layer: Layer B trend (weekly, 25% hysteresis, 10% vol) + positioning veto (COT, FINRA days-to-cover, funding z), raw vs residual-return trend",
                            "9-asset v2 basket daily (BTC, ETH, CRWV, AMD, AVGO, CEG, GLD, SLV, IREN)", 2, best,
                            f"{npass}/2 configs pass rules 1-5 (PBO {P['pbo']:.2f}); research only (D-037)", "reports/v3_h11.md", log=LOG)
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
    vt = pd.DataFrame({"first usable z": [(Z[a].first_valid_index().date().isoformat() if Z[a].first_valid_index() is not None else "never") for a in H.names],
                       "rebalances with veto active (raw)": [int(st_raw["veto_active"][a]) for a in H.names],
                       "rebalances where veto changed target (raw)": [int(st_raw["veto_binding"][a]) for a in H.names],
                       "rebalances where veto changed target (resid)": [int(st_res["veto_binding"][a]) for a in H.names],
                       "rows with a raw trend signal": [int(st_raw["avail"][a].sum()) for a in H.names],
                       "rows with a resid trend signal": [int(st_res["avail"][a].sum()) for a in H.names]}, index=H.names)
    md = ["# V3-H11 quant layer (Layer B trend + positioning veto): raw and resid", "", f"{WH.HEADER} Rules are the v1 section 4 pass rules; the DSR >= 0.95 gate stays for any 'this works' claim or real capital.", "",
          f"Spec: prereg/PREREG_v3.md (D-046), basket {', '.join(H.names)} (D-038). Layer B trend (mean sign of 21/63/126/252-day returns skipping 5 rows, weight = signal x 10% / EWMA vol / N available, "
          f"weekly rebalance, 25% hysteresis) with the positioning veto (no new GLD/SLV longs when COT managed-money net long z(156w) > 2; no new equity shorts when FINRA days-to-cover z(2y) > 2; no new BTC/ETH "
          f"longs when 7-day funding z(252d) > 2; each input only after its publication date). `raw` reads raw prices; `resid` reads residual-return prices against SMH/XLU/BTC with 252-day rolling betas through t. "
          f"D-041 short cap and D-040 side cap applied. Evaluation rows {H.ev[0].date()}..{H.ev[-1].date()} ({len(H.ev)} rows). Costs D-012/D-014/D-022, CPCV N=10 k=2 = 45 splits, label horizon 8 days, "
          f"embargo 30 days; neither config has fitted parameters, so each split sees the same book and split Sharpes differ only by test rows. DSR trial count N = {N} (after appending {TID}, 2 configs). "
          f"Date {dt.date.today().isoformat()}.", "",
          f"PBO over the 2 configs (CSCV, 16 blocks, {len(mat)} rows): **{P['pbo']:.3f}** ({P['n_combinations']} combos).", "", "## Results", ""]
    md += WH.table_lines({**rows, **{f"benchmark: {k}": v for k, v in bench.items()}}, P["pbo"])
    md += ["", "Benchmarks: same execution and cost model; DSR/PBO not applicable. SPA benchmarks are gross BTC buy-and-hold and 0.6 BTC + 0.4 GLD.", "",
           "| config | Sharpe (full OOS) | SPA p vs BTC | SPA p vs 60/40 | bootstrap Sharpe p5 | max DD median | max DD p95 | P(losing year) |", "|---|---|---|---|---|---|---|---|"]
    for k in CONFIGS:
        r, b = rows[k], rows[k]["boot"]
        md.append(f"| {k} | {r['sr']:.2f} | {r['spa_btc']:.4f} | {r['spa_6040']:.4f} | {b['sharpe_p5']:.2f} | {b['maxdd_median']:.3f} | {b['maxdd_p95']:.3f} | {b['p_losing_year']:.3f} |")
    md += ["", "## Rules 1-5 (v1 section 4) and verdict", "", "| config | " + " | ".join(rows["raw"]["rules"]) + " | DSR >= 0.95 | verdict | reason |",
           "|---|" + "---|" * (len(rows["raw"]["rules"]) + 3)]
    for k in CONFIGS:
        r = rows[k]
        failed = [n for n, v in r["rules"].items() if not v] + ([] if r["dsr"] >= 0.95 else ["DSR<0.95"])
        md.append(f"| {k} | " + " | ".join("PASS" if v else "FAIL" for v in r["rules"].values()) + f" | {'PASS' if r['dsr'] >= 0.95 else 'FAIL'} | "
                  f"{'PASS (rules 1-5)' if r['pass'] else 'FAIL'} | {'all of rules 1-5 met' if r['pass'] else 'failed: ' + ', '.join(failed)} |")
    md += ["", "## Veto diagnostics and signal availability", "", "| asset | " + " | ".join(vt.columns) + " |", "|---|" + "---|" * len(vt.columns)]
    md += [f"| {a} | " + " | ".join(str(vt.loc[a, c]) for c in vt.columns) + " |" for a in vt.index]
    md += ["", "## Data gaps (connectors/macro_v3.py; missing input = clause False / context 0, nothing substituted)", ""] + WH.gaps_table()
    md += ["", "## Implementation notes (choices the brief left open)", "",
           "- The veto clips the rebalance target before the hysteresis band: T' = min(T, max(held, 0)) for 'no new longs', T' = max(T, min(held, 0)) for 'no new shorts'. A held position may stay or shrink; it is never forced out by the veto.",
           "- COT: managed-money net long = long - short contracts (disaggregated futures only, GOLD / SLV on COMEX), z over the trailing 156 weekly observations (min 104); knowledge date = release Friday. "
           "FINRA: reported days-to-cover, z over the trailing 730 days (min 24 observations), usable from the business day after publication (settlement + 7 business days). Funding: Hyperliquid funding where "
           "available else Deribit, 7-day sum, 252-day z, +1 business day lag.",
           "- `resid`: positions are in the asset itself (no proxy hedge); the signal reads the residual price index, the size uses the asset's own vol. The trend rule needs 257 rows of the residual index and the "
           "betas 252 rows, so `resid` signals start late (table above): CRWV never gets a `resid` signal in this sample (listed 2025-03) and is simply not traded under `resid`; IREN, CEG, ETH join late.",
           "- Layer B availability is used for every asset (>= 257 rows), which is stricter than the 252-row rule in the prereg. With no veto and raw prices the book equals trend.layer_b.basket_weights exactly (tested).",
           f"- Wall time {time.time() - t0:.0f}s.", ""]
    out = (SCR / "v3_h11.md") if DRY else (ROOT / "reports" / "v3_h11.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(md))
    for k in CONFIGS:
        x = rows[k]
        print("SUMMARY", k, round(x["med"], 3), x["npos"], round(x["med2"], 3), round(x["med3"], 3), round(x["mdd"], 1), round(x["ann"], 2), round(x["dsr"], 4),
              round(x["corr"], 2), round(x["alpha"], 2), "PASS" if x["pass"] else "FAIL", x["rules"])
    print("PBO", P["pbo"])


if __name__ == "__main__":
    main()
