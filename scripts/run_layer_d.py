"""T4.3: Layer D (factor blend) through the harness. REPORTED ONLY, excluded from pass/fail evidence (prereg section 2, D-012).
Run: python3 scripts/run_layer_d.py"""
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

import pandas as pd  # noqa: E402

from factors import layer_d  # noqa: E402
from validation.bootstrap import bootstrap_report  # noqa: E402
from validation.cpcv import cpcv_splits  # noqa: E402
from validation.dsr import deflated_sharpe, trial_count  # noqa: E402
from validation.pbo import pbo as pbo_fn  # noqa: E402
from validation.report_card import to_markdown  # noqa: E402
from validation.spa import benchmark_60_40, spa_test  # noqa: E402
from xsection.layer_c import run as lc_run  # noqa: E402

TRIAL_LOG = ROOT / "prereg" / "TRIAL_LOG.md"
HEADER = "**Layer D: reported only — excluded from pass/fail evidence (prereg §2).**"


def append_trial(best: str, log=TRIAL_LOG) -> bool:
    """Append ONE row to '## New trials' (idempotent on id D-L)."""
    lines = Path(log).read_text().splitlines(keepends=True)
    if any(l.startswith("| D-L |") for l in lines):
        return False
    start = next(i for i, l in enumerate(lines) if l.strip().lower().startswith("## new trials"))
    last = start
    for i in range(start + 1, len(lines)):
        if lines[i].startswith("|"):
            last = i
        elif lines[i].strip() and last > start:
            break
    row = (f"| D-L | {dt.date.today().isoformat()} | Layer D factor blend via harness, prereg costs (reported only) | "
           f"PIT top-30 Bitget crypto perps | 2 | {best} | reported only | reports/layerD.md |\n")
    lines.insert(last + 1, row)
    Path(log).write_text("".join(lines))
    return True


def main():
    t0 = time.time()
    C, QV, F, sig, adv = layer_d.make_panel()
    res, sigs = {}, {}
    for cfg in layer_d.CONFIGS:
        w = layer_d.weights(cfg)
        sigs[cfg] = layer_d.signals(cfg, w)
        res[cfg] = layer_d.run_nets(w, C, F, sig, adv)
        print(f"{cfg}: {len(w)} decision stamps, {len(sigs[cfg])} signal rows, t={time.time() - t0:.0f}s", flush=True)
    stamps = res["5factor"]["base"].index.union(res["lowvol_only"]["base"].index)
    splits = cpcv_splits(stamps, label_horizon=pd.Timedelta(hours=25))
    S = []
    for cfg, r in res.items():
        for key, col in (("base", "sharpe"), ("costs_x2", "sharpe_costx2"), ("delay1", "sharpe_delay1")):
            ss = layer_d.split_sharpes_d(r[key].reindex(stamps), splits, stamps)
            for i, v in enumerate(ss):
                S.append({"config": cfg, "split": i, "metric": col, "v": v})
    S = pd.DataFrame(S).pivot_table(index=["config", "split"], columns="metric", values="v").reset_index()
    med = S.groupby("config").sharpe.median()
    share = S.groupby("config").sharpe.apply(lambda s: float((s > 0).mean()))
    med2, med3 = S.groupby("config").sharpe_costx2.median(), S.groupby("config").sharpe_delay1.median()
    daily = pd.DataFrame({c: r["base"] for c, r in res.items()}).dropna()
    daily.index = daily.index.normalize()  # one decision stamp per day; benchmarks are keyed by date
    p = pbo_fn(daily) if len(daily) >= 32 else {"pbo": float("nan"), "n_combinations": 0}
    best = "; ".join(f"{c} {med[c]:.2f}" for c in layer_d.CONFIGS)
    n_before = trial_count()
    added = append_trial(f"median split Sharpe {best}")
    N = trial_count()
    print(f"trial log row added={added}; trial_count {n_before} -> {N}", flush=True)
    btc, gld = lc_run.btc_gld_daily(stamps[0].hour)
    bench = {"BTC buy-and-hold": btc, "60/40 BTC/GLD": benchmark_60_40(btc, gld.reindex(btc.index).fillna(0.0))}
    md = ["# Layer D report", "", HEADER, "",
          f"Configs: 5factor, lowvol_only. Daily decision stamps {len(stamps)}, {len(splits)} CPCV splits (label horizon 25 h), "
          f"trial count N = {N}. Date {dt.date.today().isoformat()}.", ""]
    for cfg in layer_d.CONFIGS:
        net = daily[cfg]
        rules = {"rule1": bool(med[cfg] > 0), "rule2": bool(share[cfg] >= 0.6), "rule3": bool(p["pbo"] <= 0.4),
                 "rule4": bool(med2[cfg] > 0), "rule5": bool(med3[cfg] > 0)}
        card = {"n_splits": int((S.config == cfg).sum()), "median_split_sharpe": float(med[cfg]),
                "share_splits_positive": float(share[cfg]), "pbo": p,
                "dsr": deflated_sharpe(net, N, periods_per_year=365),
                "spa": {k: spa_test(net, b) for k, b in bench.items()},
                "bootstrap": bootstrap_report(net, n_paths=10_000, mean_block=21, periods_per_year=365),
                "stressed_median_split_sharpe": {"costs_x2": float(med2[cfg]), "delay_plus_1": float(med3[cfg])},
                "rules": rules, "pass_all_rules": all(rules.values())}
        md.append(to_markdown(card, f"Layer D {cfg} (information only)"))
    md += [f"Wall time: {time.time() - t0:.0f}s", ""]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "layerD.md").write_text("\n".join(md))
    S.to_csv(ROOT / "reports" / "layerD_splits.csv", index=False)
    out = ROOT / "data" / "layerD"
    out.mkdir(parents=True, exist_ok=True)
    pd.concat({f"{c}_{k}": r[k] for c, r in res.items() for k in ("base", "costs_x2", "delay1")}, axis=1).to_parquet(out / "daily.parquet")
    print((ROOT / "reports" / "layerD.md").read_text())


if __name__ == "__main__":
    main()
