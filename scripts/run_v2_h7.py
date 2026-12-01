"""V2-H7: Hull-style bounded-Kelly sizing of the 50/50 risk-weighted B + D book (plain vs kelly). Run: python3 scripts/run_v2_h7.py
Research only (D-037)."""
import datetime as dt
import os
import sys
import time
from collections import Counter
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "2")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from connectors import layerab as L  # noqa: E402
from factors import layer_d  # noqa: E402
from stack import sizing as Z  # noqa: E402
from trend import layer_b as B  # noqa: E402
from validation.bootstrap import bootstrap_report  # noqa: E402
from validation.cpcv import cpcv_splits  # noqa: E402
from validation.dsr import deflated_sharpe, trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402
from validation.report_card import to_markdown  # noqa: E402
from validation.spa import benchmark_60_40, spa_test  # noqa: E402
from validation.stress import metrics as stress_metrics  # noqa: E402

TRIAL_LOG = ROOT / "prereg" / "TRIAL_LOG.md"
TRIAL_ID = "V2-H7"
HEADER = "Research only. No component has passed validation (D-037)."
VARIANTS = ("base", "costs_x2", "delay1")
HORIZON, EMBARGO = pd.Timedelta(days=8), pd.Timedelta(days=30)


def append_trial(best: str, verdict: str, log=TRIAL_LOG) -> bool:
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
    row = (f"| {TRIAL_ID} | {dt.date.today().isoformat()} | Hull-style bounded-Kelly sizing (k in {{0.5,1}}, s in {{50,100}} fit on train) of the "
           f"50/50 risk-weighted Layer B (v2 basket) + Layer D 5-factor book vs plain 10% vol-target book | "
           f"9-asset v2 basket + PIT top-30 crypto perps, business-day | 2 | {best} | {verdict} | reports/v2_h7.md |\n")
    lines.insert(last + 1, row)
    Path(log).write_text("".join(lines))
    return True


def load_sleeves():
    """Business-day net returns per variant for sleeves B (v2 basket, weekly trend) and D (5-factor). Labels = decision date."""
    Cf, Vf = L.basket_panel(L.BASKET_V2)
    names = list(L.BASKET_V2)
    W, _, dates = B.basket_weights(Cf)
    nb = {k: v[v.index >= dates[0]] for k, v in B.run_nets(Cf, Vf, W, names).items()}
    C, QV, F, sig, adv = layer_d.make_panel()
    nd = layer_d.run_nets(layer_d.weights("5factor"), C, F, sig, adv)
    out = {}
    for v in VARIANTS:
        d = nd[v].copy()
        day = d.index.normalize()
        # weekend decisions roll forward into the next business day label (Sat+Sun+Mon stamps -> Monday)
        lab = pd.DatetimeIndex([x if x.weekday() < 5 else x + pd.offsets.BDay(1) for x in day])
        out[v] = pd.DataFrame({"B": nb[v], "D": d.groupby(lab).sum()})
    return out, Cf


def main():
    t0 = time.time()
    sl, Cf = load_sleeves()
    print(f"sleeves loaded t={time.time() - t0:.0f}s", flush=True)
    plain = {v: Z.combine(sl[v].dropna())["net"] for v in VARIANTS}
    kel = {v: {ks: Z.combine(sl[v].dropna(), *ks)["net"] for ks in Z.COMBOS} for v in VARIANTS}
    idx = plain["base"].dropna().index
    for v in VARIANTS:
        plain[v] = plain[v].reindex(idx)
        kel[v] = {ks: n.reindex(idx) for ks, n in kel[v].items()}
    splits = cpcv_splits(idx, label_horizon=HORIZON, embargo=EMBARGO)
    print(f"{len(idx)} rows {idx[0].date()}..{idx[-1].date()}, {len(splits)} splits", flush=True)
    S = {c: {v: [] for v in VARIANTS} for c in ("plain", "kelly")}
    chosen, ks_per_row = [], [[] for _ in range(len(idx))]
    for sp in splits:
        ks = Z.choose_ks(kel["base"], sp.train_idx)
        chosen.append(ks)
        for v in VARIANTS:
            S["plain"][v].append(Z.sharpe(plain[v].to_numpy(float)[sp.test_idx]))
            S["kelly"][v].append(Z.sharpe(kel[v][ks].to_numpy(float)[sp.test_idx]))
        kb = kel["base"][ks].to_numpy(float)
        for i in sp.test_idx:
            ks_per_row[i].append(kb[i])
    oos_kelly = pd.Series([np.mean(r) for r in ks_per_row], index=idx)
    daily = pd.DataFrame({"plain": plain["base"], "kelly": oos_kelly})
    p = pbo_fn(daily)
    cnt = Counter(chosen)
    med = {c: {v: float(np.median(S[c][v])) for v in VARIANTS} for c in S}
    npos = {c: int((np.array(S[c]["base"]) > 0).sum()) for c in S}
    best = "; ".join(f"{c} median split Sharpe {med[c]['base']:.2f}" for c in S)
    n_pass = sum(bool(med[c]["base"] > 0 and npos[c] >= 27 and p["pbo"] < 0.5 and med[c]["costs_x2"] > 0 and med[c]["delay1"] > 0) for c in S)
    verdict = f"{n_pass}/2 configs pass v1 section 4 rules; PBO {p['pbo']:.2f}; research only (D-037)"
    n_before = trial_count()
    added = append_trial(best, verdict)
    N = trial_count()
    print(f"trial row added={added}; trial_count {n_before} -> {N}", flush=True)
    btc = L.period_returns(Cf[["BTC"]], 1)["BTC"].reindex(idx)
    gld = L.period_returns(Cf[["GLD"]], 1)["GLD"].reindex(idx).fillna(0.0)
    bench = {"BTC buy-and-hold": btc, "60/40 BTC/GLD": benchmark_60_40(btc, gld)}
    cor = sl["base"].dropna().corr().loc["B", "D"]
    md = ["# V2-H7 Hull-style bounded-Kelly sizing, B + D book", "", HEADER, "",
          f"Book: 50/50 risk-weighted (inverse 60-day EWMA vol) Layer B (v2 basket, weekly rule) + Layer D 5-factor (daily, summed into "
          f"business-day buckets; weekend decisions roll into Monday). `plain` = combined book at 10% annual vol target (60-day EWMA of the "
          f"combined book's returns). `kelly` = per-sleeve bounded-Kelly multiplier (smoothing 0.75/0.25), book rescaled to the same 10% target; "
          f"(k, s) in {{0.5,1}} x {{50,100}} chosen per CPCV split on train rows (max train Sharpe), applied to test rows. "
          f"Rows {idx[0].date()}..{idx[-1].date()} ({len(idx)}), CPCV N=10, k=2 ({len(splits)} splits), label horizon 8 d, embargo 30 d, 252 periods/yr. "
          f"Trial count N = {N}. Date {dt.date.today().isoformat()}.", "",
          f"PBO over the 2 configs: {p['pbo']:.3f} ({p['n_combinations']} combos). Sleeve correlation B/D (net, common rows): {cor:.2f}.", "",
          "Chosen (k, s) across the 45 splits: " + ", ".join(f"k={k}, s={s:g}: {n}" for (k, s), n in sorted(cnt.items())) + ".", ""]
    summary = {}
    for c in ("plain", "kelly"):
        net = daily[c].dropna()
        m = stress_metrics(net, 252)
        rules = {"rule1": med[c]["base"] > 0, "rule2": npos[c] >= 27, "rule3": p["pbo"] < 0.5, "rule4": med[c]["costs_x2"] > 0,
                 "rule5": med[c]["delay1"] > 0}
        card = {"n_splits": len(splits), "median_split_sharpe": med[c]["base"], "share_splits_positive": npos[c] / len(splits), "pbo": p,
                "dsr": deflated_sharpe(net, N, periods_per_year=252),
                "spa": {k: spa_test(net, b) for k, b in bench.items()},
                "bootstrap": bootstrap_report(net, n_paths=10_000, mean_block=21, periods_per_year=252),
                "stressed_median_split_sharpe": {"costs_x2": med[c]["costs_x2"], "delay_plus_1": med[c]["delay1"]},
                "rules": rules, "pass_all_rules": all(rules.values())}
        md.append(to_markdown(card, f"V2-H7 {c}"))
        md.append(f"Splits positive: {npos[c]}/{len(splits)}. Max drawdown (daily compounded): {m['max_dd']:.3f}. "
                  f"Full-sample Sharpe {m['sharpe']:.2f}, ann. return {m['ann_return']:.3f}. v1 section 4: {'PASS' if card['pass_all_rules'] else 'FAIL'} "
                  f"(PBO rule uses < 0.5).\n")
        summary[c] = (med[c], npos[c], card["pass_all_rules"], card["dsr"]["dsr"], m["max_dd"])
    md += ["## Notes", "",
           "- Statistics used at row t (sleeve mu, sigma^2, sleeve vol weights, book vol scale) use only returns realised by t, i.e. rows <= t-2 "
           "(1-bar fill delay plus one holding bar); this lag is a choice the brief left open.",
           "- Until 126 (mu) / 63 (sigma^2) observations exist the multiplier is 1; book vol scale capped at 3x. The vol scale multiplies net returns "
           "(costs scale linearly with leverage; the square-root slippage term is not exactly linear).",
           "- `kelly` full-sample series (DSR, PBO, SPA, bootstrap, max DD) = per row, the mean over the splits testing that row of the net of that "
           "split's chosen (k, s). Costs x2 and +1 day rerun both sleeves with their own stressed nets and re-run the sizing.",
           "- Layer D daily stamps start 2024-12 so the common sample is short (about two years); the first half of it runs with multiplier 1.", "",
           f"Wall time: {time.time() - t0:.0f}s", ""]
    (ROOT / "reports" / "v2_h7.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
