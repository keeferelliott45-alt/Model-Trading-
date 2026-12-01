"""D-040: rerun Layer C books (h24, h12, h6) and V2-H8-C from cached predictions, old (cap_sides=False) vs corrected (cap_sides=True).
No retraining, no TRIAL_LOG row. Run: python3 scripts/run_d040_rerun.py  -> reports/layerC_D040_corrected.md"""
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

from factors import short_filter as sf  # noqa: E402
from validation.cpcv import cpcv_splits  # noqa: E402
from validation.dsr import deflated_sharpe, trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402
from xsection.layer_c import book, data, models, run as lc_run  # noqa: E402

HEADER = "Research only. No component has passed validation (D-037)."
CONFIGS = lc_run.CONFIGS
SEEDS = range(5)


def load_split(d: Path, ii: int):
    preds = {(m, s): pd.read_parquet(d / f"split{ii:02d}_{m}_seed{s}.parquet")["pred"] for m in models.MODELS for s in SEEDS}
    slope = json.loads((d / f"split{ii:02d}_slope.json").read_text())["slope"]
    return preds, slope


def rerun_horizon(h, C, QV, F, cap, weight_filter=None, only=None):
    """Mirrors run_horizon's per-split books and final OOS series, from cache. Returns per-config dict."""
    d = ROOT / "data" / "layerC" / f"h{h}"
    ctx = book.make_context(C, QV, F, h)
    cfgs = only or CONFIGS
    split_data = {ii: load_split(d, ii) for ii in range(45)}
    ts = pd.DatetimeIndex(sorted(set().union(*[set(next(iter(p.values())).index.get_level_values("t")) for p, _ in split_data.values()])))
    splits = cpcv_splits(ts, label_horizon=pd.Timedelta(hours=h + 1))
    assert len(splits) == 45
    rows, pieces = [], {c: [] for c in cfgs}
    for ii, sp in enumerate(splits):
        preds, slope = split_data[ii]
        test_ts = ts[sp.test_idx]
        grid = book.grid_labels(ts, h, subset=test_ts)
        for c in cfgs:
            p = lc_run.config_pred(preds, c)
            pieces[c].append((p, slope, test_ts))
            n = book.run_nets(lc_run.to_wide(p, grid, C.columns), slope, ctx, weight_filter=weight_filter, cap_sides=cap)
            rows.append(dict(config=c, split=ii, sharpe=book.ann_sharpe(n["base"], h), sharpe_costx2=book.ann_sharpe(n["costs_x2"], h),
                             sharpe_delay1=book.ann_sharpe(n["delay1"], h)))
    S = pd.DataFrame(rows)
    S[["sharpe", "sharpe_costx2", "sharpe_delay1"]] = S[["sharpe", "sharpe_costx2", "sharpe_delay1"]].fillna(0.0)  # D-031
    out = {}
    for c in cfgs:
        allp = pd.concat([p for p, _, _ in pieces[c]]).groupby(level=["t", "coin"]).mean()
        sl = pd.concat([pd.Series(s, index=tt) for _, s, tt in pieces[c]]).groupby(level=0).mean()
        covered = pd.DatetimeIndex(allp.index.get_level_values("t").unique()).sort_values()
        grid = book.grid_labels(ts, h, subset=covered)
        n = book.run_nets(lc_run.to_wide(allp, grid, C.columns), sl, ctx, weight_filter=weight_filter, cap_sides=cap)
        W = n["weights"]
        out[c] = dict(S=S[S.config == c].reset_index(drop=True), daily=lc_run.to_daily(n["base"]),
                      long_gross=float(W.clip(lower=0).sum(axis=1).mean()), short_gross=float((-W.clip(upper=0)).sum(axis=1).mean()))
    return out


def summarize(res, pbo_val):
    S = res["S"]
    return dict(median=float(S.sharpe.median()), pos=int((S.sharpe > 0).sum()), x2=float(S.sharpe_costx2.median()),
                d1=float(S.sharpe_delay1.median()), lg=res["long_gross"], sg=res["short_gross"],
                passed=bool(S.sharpe.median() > 0 and (S.sharpe > 0).mean() >= 0.6 and pbo_val <= 0.4
                            and S.sharpe_costx2.median() > 0 and S.sharpe_delay1.median() > 0))


def main():
    t0 = time.time()
    C, _, _, QV = data.load_panel()
    F = data.funding_panel(C.index, C.columns)
    R = {"old": {}, "new": {}}
    for h in (24, 12, 6):
        for k, cap in (("old", False), ("new", True)):
            R[k][h] = rerun_horizon(h, C, QV, F, cap)
            print(f"h{h} {k} done t={time.time() - t0:.0f}s", flush=True)
    # old reproduction check against the cached final OOS daily series
    for h in (24, 12, 6):
        cached = pd.read_parquet(ROOT / "data" / "layerC" / f"h{h}" / "oos_daily.parquet")
        for c in CONFIGS:
            diff = float((R["old"][h][c]["daily"] - cached[c].reindex(R["old"][h][c]["daily"].index)).abs().max())
            assert diff < 1e-9, (h, c, diff)
    print("old books reproduce cached oos_daily exactly", flush=True)
    pbo = {}
    for k in ("old", "new"):
        M = pd.concat([pd.DataFrame({c: R[k][h][c]["daily"] for c in CONFIGS}).add_prefix(f"h{h}_") for h in (24, 12, 6)],
                      axis=1, join="inner").dropna()
        pbo[k] = pbo_fn(M)
    # ---- V2-H8 Layer C (h24 MLP), without/with short filter, old vs corrected
    dv, fb = sf.trailing_dollar_volume(QV), sf.first_bar(C)
    uni = data.universe(C, QV)
    wf = lambda W: sf.filter_shorts(W, sf.short_allowed(W.index, fb, dv, uni))  # noqa: E731
    h8 = {}
    for k, cap in (("old", False), ("new", True)):
        for name, f in (("without", None), ("with", wf)):
            h8[(k, name)] = rerun_horizon(24, C, QV, F, cap, weight_filter=f, only=("mlp",))["mlp"]
            print(f"h8 {k} {name} done t={time.time() - t0:.0f}s", flush=True)
    N = trial_count()
    md = ["# Layer C D-040 corrected book (per-side gross cap)", "", HEADER, "",
          f"Date {dt.date.today().isoformat()}. D-040 bug fix: after the 38 bps band step each side is scaled down proportionally so long gross <= 0.5 "
          f"and short gross <= 0.5 (never up, never flipped; the scaled weights are the held state). Same cached per-split predictions "
          f"(`data/layerC/h{{24,12,6}}/`), no retraining, same metrics as the original reports (D-031: flat splits count as Sharpe 0; "
          f"rule 3 as in the original runner, PBO <= 0.4). No TRIAL_LOG rows (bug-fix rerun of existing configs). Trial count N = {N} unchanged. "
          f"`old` = cap_sides=False, reproduces the cached original final OOS series to < 1e-9.", "",
          f"PBO over the 12 configs: old {pbo['old']['pbo']:.3f}, corrected {pbo['new']['pbo']:.3f} ({pbo['new']['n_combinations']} combos).", "",
          "| h | config | version | median split Sharpe | positive /45 | costs x2 | +1 bar | mean long gross | mean short gross | rules 1-5 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    n_pass = {"old": 0, "new": 0}
    for h in (24, 12, 6):
        for c in CONFIGS:
            for k in ("old", "new"):
                s = summarize(R[k][h][c], pbo[k]["pbo"])
                n_pass[k] += s["passed"]
                md.append(f"| {h} | {c} | {k} | {s['median']:.3f} | {s['pos']} | {s['x2']:.3f} | {s['d1']:.3f} | {s['lg']:.3f} | {s['sg']:.3f} | {'PASS' if s['passed'] else 'FAIL'} |")
    md += ["", f"Configs passing rules 1-5 (of 12): old {n_pass['old']}, corrected {n_pass['new']}.", "",
           "## V2-H8 on Layer C (h24 MLP), short filter without / with", "",
           "| book | version | median split Sharpe | positive /45 | costs x2 | +1 bar | mean long gross | mean short gross | DSR | SR/yr |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for k in ("old", "new"):
        for name in ("without", "with"):
            r = h8[(k, name)]
            s = summarize(r, 0.0)
            dsr = deflated_sharpe(r["daily"].dropna(), N, periods_per_year=365)
            md.append(f"| {name} | {k} | {s['median']:.3f} | {s['pos']} | {s['x2']:.3f} | {s['d1']:.3f} | {s['lg']:.3f} | {s['sg']:.3f} | {dsr['dsr']:.4f} | {dsr['sr_annual']:.2f} |")
    md += ["", "`old` rows reproduce reports/v2_h8.md (without 0.158, with 1.00). DSR on the daily net series of the final OOS path.",
           f"", f"Wall time: {time.time() - t0:.0f}s", ""]
    (ROOT / "reports" / "layerC_D040_corrected.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
