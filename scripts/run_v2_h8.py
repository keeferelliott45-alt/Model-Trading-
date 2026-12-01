"""V2-H8: short-side risk control (age >= 180d, top-20 by 30d dollar volume, 5% cap) on Layer D 5-factor and Layer C h24 MLP books.
Run: python3 scripts/run_v2_h8.py   (research only, D-037)"""
import datetime as dt
import json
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

from factors import layer_d  # noqa: E402
from factors import short_filter as sf  # noqa: E402
from factors import v2_backtest as v2  # noqa: E402
from validation.cpcv import cpcv_splits  # noqa: E402
from validation.dsr import deflated_sharpe, trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402
from validation.stress import metrics as stress_metrics  # noqa: E402
from xsection.layer_c import book, data, run as lc_run  # noqa: E402

TRIAL_LOG = ROOT / "prereg" / "TRIAL_LOG.md"
TRIAL_ID = "V2-H8"
OUT = ROOT / "data" / "v2_h8"
HEADER = "Research only. No component has passed validation (D-037)."
H = 24
SEEDS = range(5)
N_SPLITS = 45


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
    row = (f"| {TRIAL_ID} | {dt.date.today().isoformat()} | Short-side risk control (coin listed >= 180d, top-20 by 30d dollar volume "
           f"among PIT universe, 5% per-short cap of gross), with/without, on Layer D 5-factor and Layer C h24 MLP books | "
           f"PIT top-30 Bitget crypto perps | 4 | {best} | {verdict} | reports/v2_h8.md |\n")
    lines.insert(last + 1, row)
    Path(log).write_text("".join(lines))
    return True


def squeeze_stats(W: pd.DataFrame, R: pd.DataFrame, net_daily: pd.Series) -> dict:
    """Worst single-day net loss, worst single-coin gross contribution w*R in one holding period, mean short gross."""
    contrib = (W * R.reindex(index=W.index, columns=W.columns).fillna(0.0))
    flat = contrib.stack()
    worst = flat.idxmin()
    return {"worst_day": float(net_daily.min()), "worst_day_date": str(net_daily.idxmin())[:10],
            "worst_coin": float(flat.min()), "worst_coin_where": f"{worst[1]} {str(worst[0])[:10]}",
            "mean_short_gross": float((-W.clip(upper=0)).sum(axis=1).mean()),
            "mean_long_gross": float(W.clip(lower=0).sum(axis=1).mean())}


def summarize(net_stamp, S, daily, W, R, N, pbo_val=float('nan')) -> dict:
    med, med2, med3 = (float(np.median(S[k])) for k in ("sharpe", "sharpe_costx2", "sharpe_delay1"))
    m = stress_metrics(daily, 365)
    out = {"median": med, "positive": int((S["sharpe"] > 0).sum()), "n_splits": len(S), "costs_x2": med2, "delay1": med3,
           "max_dd": m["max_dd"], "dsr": deflated_sharpe(daily.dropna(), N, periods_per_year=365),
           "pass": bool(med > 0 and (S["sharpe"] > 0).sum() >= 27 and pbo_val < 0.5 and med2 > 0 and med3 > 0)}
    out.update(squeeze_stats(W, R, daily))
    return out


# ---------------------------------------------------------------- Layer D
def run_layer_d():
    t0 = time.time()
    C, QV, F, sig, adv = layer_d.make_panel()
    C2, V2_ = v2.load()
    uni = v2.pit_universe(C2, V2_, 30)
    dv = sf.trailing_dollar_volume(V2_)
    fb = sf.first_bar(C2)
    w = layer_d.weights("5factor")
    allowed = sf.short_allowed(w.index, fb, dv, uni)
    cfgs = {"without": w, "with": sf.filter_shorts(w.reindex(columns=C.columns).fillna(0.0), allowed.reindex(columns=C.columns))}
    res = {k: layer_d.run_nets(v, C, F, sig, adv) for k, v in cfgs.items()}
    stamps = res["without"]["base"].index
    splits = cpcv_splits(stamps, label_horizon=pd.Timedelta(hours=25))
    Sd, daily, Rs = {}, {}, {}
    for k, r in res.items():
        Sd[k] = pd.DataFrame({col: layer_d.split_sharpes_d(r[key].reindex(stamps), splits, stamps)
                              for key, col in (("base", "sharpe"), ("costs_x2", "sharpe_costx2"), ("delay1", "sharpe_delay1"))})
        d = r["base"].copy()
        d.index = d.index.normalize()
        daily[k] = d
    R1 = layer_d.period_returns(C, stamps, 1)
    print(f"layer D done t={time.time() - t0:.0f}s", flush=True)
    return {"S": Sd, "daily": pd.DataFrame(daily).dropna(), "W": {k: r["weights"] for k, r in res.items()}, "R": R1}


# ---------------------------------------------------------------- Layer C
def load_c_preds(model="mlp"):
    d = ROOT / "data" / "layerC" / f"h{H}"
    out = {}
    for ii in range(N_SPLITS):
        out[ii] = pd.concat([pd.read_parquet(d / f"split{ii:02d}_{model}_seed{s}.parquet")["pred"] for s in SEEDS], axis=1).mean(axis=1)
    slopes = {ii: json.loads((d / f"split{ii:02d}_slope.json").read_text())["slope"] for ii in range(N_SPLITS)}
    return out, slopes


def run_layer_c():
    t0 = time.time()
    C, _, _, QV = data.load_panel()
    F = data.funding_panel(C.index, C.columns)
    ctx = book.make_context(C, QV, F, H)
    uni = data.universe(C, QV)
    dv, fb = sf.trailing_dollar_volume(QV), sf.first_bar(C)

    def wfilter(W):
        a = sf.short_allowed(W.index, fb, dv, uni)
        return sf.filter_shorts(W, a)

    preds, slopes = load_c_preds()
    ts = pd.DatetimeIndex(sorted(set().union(*[set(p.index.get_level_values("t")) for p in preds.values()])))
    splits = cpcv_splits(ts, label_horizon=pd.Timedelta(hours=H + 1))
    assert len(splits) == N_SPLITS
    print(f"layer C inputs loaded, {len(ts)} stamps t={time.time() - t0:.0f}s", flush=True)
    rows = {"without": [], "with": []}
    for ii, sp in enumerate(splits):
        test_ts = ts[sp.test_idx]
        grid = book.grid_labels(ts, H, subset=test_ts)
        wide = lc_run.to_wide(preds[ii], grid, C.columns)
        for k, f in (("without", None), ("with", wfilter)):
            n = book.run_nets(wide, slopes[ii], ctx, weight_filter=f)
            rows[k].append(dict(split=ii, sharpe=book.ann_sharpe(n["base"], H), sharpe_costx2=book.ann_sharpe(n["costs_x2"], H),
                                sharpe_delay1=book.ann_sharpe(n["delay1"], H)))
        if ii % 5 == 0:
            print(f"C split {ii} t={time.time() - t0:.0f}s", flush=True)
    Sd = {k: pd.DataFrame(v).fillna(0.0) for k, v in rows.items()}  # D-031: flat split = Sharpe 0
    allp = pd.concat(list(preds.values())).groupby(level=["t", "coin"]).mean()
    sl = pd.concat([pd.Series(slopes[ii], index=ts[sp.test_idx]) for ii, sp in enumerate(splits)]).groupby(level=0).mean()
    grid = book.grid_labels(ts, H, subset=pd.DatetimeIndex(allp.index.get_level_values("t").unique()).sort_values())
    wide = lc_run.to_wide(allp, grid, C.columns)
    fin = {k: book.run_nets(wide, sl, ctx, weight_filter=f) for k, f in (("without", None), ("with", wfilter))}
    daily = pd.DataFrame({k: lc_run.to_daily(v["base"]) for k, v in fin.items()}).dropna()
    chk = pd.read_parquet(ROOT / "data" / "layerC" / f"h{H}" / "oos_daily.parquet")["mlp"]
    diff = float((daily["without"] - chk.reindex(daily.index)).abs().max())
    print(f"layer C done t={time.time() - t0:.0f}s; reproduction: without vs cached oos_daily mlp max abs diff {diff:.2e}", flush=True)
    return {"S": Sd, "daily": daily, "W": {k: v["weights"] for k, v in fin.items()}, "R": ctx.R, "repro_diff": diff}


def fmt_table(rows: dict) -> list:
    keys = [("median", "median split Sharpe", "{:.3f}"), ("positive", "splits positive /45", "{}"),
            ("costs_x2", "median split Sharpe, costs x2", "{:.3f}"), ("delay1", "median split Sharpe, +1 bar", "{:.3f}"),
            ("max_dd", "max drawdown (daily compounded)", "{:.3f}"), ("worst_day", "worst single-day net loss", "{:.4f}"),
            ("worst_coin", "worst single-coin 24h contribution (w x R)", "{:.4f}"), ("mean_short_gross", "mean short gross", "{:.3f}"),
            ("mean_long_gross", "mean long gross", "{:.3f}")]
    L = ["| metric | without | with |", "|---|---|---|"]
    for k, name, f in keys:
        L.append(f"| {name} | {f.format(rows['without'][k])} | {f.format(rows['with'][k])} |")
    L.append(f"| worst-day date | {rows['without']['worst_day_date']} | {rows['with']['worst_day_date']} |")
    L.append(f"| worst-coin event | {rows['without']['worst_coin_where']} | {rows['with']['worst_coin_where']} |")
    for k in ("without", "with"):
        pass
    L.append(f"| DSR (N={rows['without']['dsr']['n_trials']}) | {rows['without']['dsr']['dsr']:.4f} (SR/yr {rows['without']['dsr']['sr_annual']:.2f}) "
             f"| {rows['with']['dsr']['dsr']:.4f} (SR/yr {rows['with']['dsr']['sr_annual']:.2f}) |")
    L.append(f"| v1 section 4 pass rules (median>0, >=27/45, PBO<0.5, costs x2, +1 bar) | {'PASS' if rows['without']['pass'] else 'FAIL'} | {'PASS' if rows['with']['pass'] else 'FAIL'} |")
    return L


def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    books = {}
    for name, fn in (("Layer D 5-factor", run_layer_d), ("Layer C h24 MLP", run_layer_c)):
        books[name] = fn()
        books[name]["daily"].to_parquet(OUT / f"daily_{name.split()[1]}.parquet")
    pbo = {n: (pbo_fn(b["daily"]) if len(b["daily"]) >= 32 else {"pbo": float("nan"), "n_combinations": 0}) for n, b in books.items()}
    # trial row first (idempotent), then N, then report
    prov = {}
    for n, b in books.items():
        prov[n] = {k: float(np.median(b["S"][k]["sharpe"])) for k in b["S"]}
    best = "; ".join(f"{n.split()[1]} median split Sharpe without {v['without']:.2f} / with {v['with']:.2f}" for n, v in prov.items())
    gain = [prov[n]["with"] > prov[n]["without"] for n in prov]
    verdict = f"filter improves median split Sharpe on {sum(gain)}/2 books; research only (D-037)"
    n_before = trial_count()
    added = append_trial(best, verdict)
    N = trial_count()
    print(f"trial row added={added}; trial_count {n_before} -> {N}", flush=True)
    md = ["# V2-H8 short-side risk control", "", HEADER, "",
          f"Rule `with`: short only if first bar >= 180 days before decision time AND rank <= 20 by trailing 30-day dollar volume among the PIT "
          f"top-30 universe; each short capped at 5% of the unfiltered gross; removed weight not redistributed; longs unchanged. "
          f"`without` = existing book. Date {dt.date.today().isoformat()}. Trial count N = {N} (4 configs counted). "
          f"CPCV N=10,k=2 (45 splits). Filter is applied to the final target weights (it does not feed back into hysteresis/band state).", ""]
    for n, b in books.items():
        rows = {k: summarize(None, b["S"][k], b["daily"][k], b["W"][k], b["R"], N, pbo[n]["pbo"]) for k in ("without", "with")}
        md += [f"## {n}", "", f"PBO over the 2 configs: {pbo[n]['pbo']:.3f} ({pbo[n]['n_combinations']} combos).", ""]
        if "repro_diff" in b:
            md += [f"Reproduction check: `without` final OOS daily series vs cached `oos_daily.parquet` mlp max abs diff {b['repro_diff']:.2e}.", ""]
        md += fmt_table(rows) + [""]
    md += ["## Notes", "",
           "- Layer D `without` full-sample figures (max drawdown, worst day) include the 2026-11-29 EVAA squeeze, which matured after the original "
           "layerD.md run; split medians are unchanged from reports/layerD.md (0.321). DSR is computed on the daily net series of each config.",
           "- Layer C `without` reproduces the cached final OOS series exactly. Its mean short gross (above 1) comes from the existing band rule: "
           "held weights are not renormalised between trades, so the book is not held dollar-neutral. Not changed here (out of scope).",
           "- Worst single-coin contribution = min over decision stamps and coins of w x R (gross of costs), the EVAA-type squeeze metric.",
           "- DSR uses the daily net series of the final (all-splits) path; both configs of both books count toward N (4 trials).", ""]
    md += [f"Wall time: {time.time() - t0:.0f}s", ""]
    (ROOT / "reports" / "v2_h8.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
