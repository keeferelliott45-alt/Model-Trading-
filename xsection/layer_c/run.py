"""Layer C CPCV runner with checkpoint/resume and report cards (prereg section 4, D-025..D-029).

One horizon h per call. Per split: nested feature selection -> alpha slope -> models x seeds (checkpointed) ->
book on that split's test rows. Final OOS series = mean prediction over the splits testing each timestamp.
"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from validation.bootstrap import bootstrap_report
from validation.cpcv import cpcv_splits
from validation.dsr import deflated_sharpe, trial_count
from validation.pbo import pbo as pbo_fn
from validation.report_card import to_markdown
from validation.spa import benchmark_60_40, spa_test
from xsection.layer_c import book, data, models, selection
from xsection.layer_c.features import ALL_FEATURES, build_features
from xsection.layer_c.target import target

ROOT = Path(__file__).resolve().parents[2]
CONFIGS = ("lgbm", "catboost", "mlp", "blend")
TRIAL_LOG = ROOT / "prereg" / "TRIAL_LOG.md"
N_SPLITS_FULL, SEEDS_FULL = 45, tuple(range(5))


def build_dataset(h: int, max_coins=None):
    """Long frame (t, coin): features + y (ranked target) + resid + fwd, universe members only; plus panel pieces."""
    C, H, L, QV = data.load_panel(max_coins=max_coins)
    uni = data.universe(C, QV)
    F = data.funding_panel(C.index, C.columns)
    X = build_features(C, H, L, QV, F, uni)
    y, resid, fwd = target(C, uni, h)
    ti = C.index.get_indexer(X.index.get_level_values("t"))
    ci = C.columns.get_indexer(X.index.get_level_values("coin"))
    X["y"] = y.to_numpy()[ti, ci].astype("float32")
    X["resid"] = resid.to_numpy()[ti, ci]
    X["fwd"] = fwd.to_numpy()[ti, ci]
    return X, C, QV, F


def ckpt_load_or_fit(path: Path, fit_fn, timings=None, kind=None, meta=None):
    """Resume support: if the checkpoint exists it is loaded and fit_fn is not called."""
    path = Path(path)
    if path.exists():
        return pd.read_parquet(path)["pred"], False
    t0 = time.time()
    s = fit_fn()
    path.parent.mkdir(parents=True, exist_ok=True)
    s.rename("pred").astype("float64").to_frame().to_parquet(path)
    if timings is not None:
        timings.append({"kind": kind, "seconds": time.time() - t0, **(meta or {})})
    return s, True


def run_split(ds, ts_pos, split, ii, h, out_dir: Path, seeds, timings, fit_fn=None, select_fn=None, slope_fn=None):
    """Select features, alpha slope, fit/predict all models x seeds for one split. Returns (feats, slope, {(model, seed): pred})."""
    fit_fn = fit_fn or models.fit_predict
    select_fn = select_fn or selection.select_features
    slope_fn = slope_fn or book.alpha_slope
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tflag = np.zeros(len(ts_pos["ts"]), bool)
    tflag[split.train_idx] = True
    sflag = np.zeros_like(tflag)
    sflag[split.test_idx] = True
    rp = ts_pos["row_pos"]
    is_train = np.append(tflag, False)[rp] & ds["y"].notna().to_numpy()
    is_test = np.append(sflag, False)[rp]
    assert not (tflag & sflag).any()
    train_rows, test_rows = ds[is_train], ds[is_test]
    fpath, spath = out_dir / f"split{ii:02d}_features.json", out_dir / f"split{ii:02d}_slope.json"
    if fpath.exists():
        feats = json.loads(fpath.read_text())
    else:
        t0 = time.time()
        feats = select_fn(train_rows, list(ALL_FEATURES), "y", test_timestamps=ts_pos["ts"][split.test_idx])
        timings.append({"kind": "selection", "split": ii, "seconds": time.time() - t0})
        if not feats:
            raise RuntimeError(f"split {ii}: feature selection returned no features")
        fpath.write_text(json.dumps(feats))
    if spath.exists():
        slope = json.loads(spath.read_text())["slope"]
    else:
        t0 = time.time()
        slope = slope_fn(train_rows, feats, h)
        timings.append({"kind": "slope", "split": ii, "seconds": time.time() - t0})
        spath.write_text(json.dumps({"slope": slope}))
    tr = selection.subsample_rows(train_rows)
    Xtr, ytr = tr[feats].to_numpy(np.float32), tr["y"].to_numpy(np.float32)
    Xte = test_rows[feats].to_numpy(np.float32)
    preds = {}
    for m in models.MODELS:
        for s in seeds:
            p = out_dir / f"split{ii:02d}_{m}_seed{s}.parquet"
            ser, _ = ckpt_load_or_fit(
                p, lambda: pd.Series(fit_fn(m, s, Xtr, ytr, Xte), index=test_rows.index), timings, m,
                {"split": ii, "seed": s})
            preds[(m, s)] = ser
    return feats, float(slope), preds


def config_pred(preds: dict, config: str) -> pd.Series:
    avg = {m: pd.concat([v for (mm, _), v in preds.items() if mm == m], axis=1).mean(axis=1) for m in models.MODELS}
    if config == "blend":
        return pd.concat(list(avg.values()), axis=1).mean(axis=1)
    return avg[config]


def to_wide(pred: pd.Series, grid, columns) -> pd.DataFrame:
    w = pred.unstack("coin")
    return w.reindex(index=grid, columns=columns)


def rank_ic(pred: pd.Series, resid: pd.Series) -> float:
    d = pd.DataFrame({"p": pred, "r": resid}).dropna()
    g = d.groupby(level="t")
    rp, rr = g["p"].rank(), g["r"].rank()
    rp, rr = rp - rp.groupby(level="t").transform("mean"), rr - rr.groupby(level="t").transform("mean")
    num = (rp * rr).groupby(level="t").sum()
    den = np.sqrt((rp ** 2).groupby(level="t").sum() * (rr ** 2).groupby(level="t").sum())
    return float((num / den.replace(0, np.nan)).mean())


def btc_gld_period(index, grid_hour: int, h: int):
    """Benchmarks for h > 24 (V2-H2): BTC and GLD returns over the same fill-to-exit window as the strategy, at the dates of `index`
    (period start dates, grid hour `grid_hour`; filled at the close of t+1, exited h bars later; GLD over h/24 calendar days, forward-filled)."""
    b = pd.read_parquet(data.ROOT / "data" / "bars" / "BTCUSDT.parquet")
    b = b[~b.index.duplicated()].c
    b = b.reindex(pd.date_range(b.index.min(), b.index.max(), freq="h"))
    r = (b.shift(-(h + 1)) / b.shift(-1) - 1.0)
    btc = r.reindex(pd.DatetimeIndex(index) + pd.Timedelta(hours=grid_hour))
    btc.index = pd.DatetimeIndex(index)
    g = pd.read_csv(data.ROOT / "cache" / "GLD.csv", parse_dates=["date"], index_col="date")["close"]
    g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="D")).ffill()
    gr = (g.shift(-(h // 24)) / g - 1.0).reindex(pd.DatetimeIndex(index))
    return btc.dropna(), gr.dropna()


def btc_gld_daily(grid_hour: int):
    bars = data.ROOT / "data" / "bars" / "BTCUSDT.parquet"
    b = pd.read_parquet(bars)
    b = b[~b.index.duplicated()].c
    b = b.reindex(pd.date_range(b.index.min(), b.index.max(), freq="h"))
    r = (b.shift(-25) / b.shift(-1) - 1.0)
    r = r[r.index.hour == grid_hour]
    r.index = r.index.normalize()
    g = pd.read_csv(data.ROOT / "cache" / "GLD.csv", parse_dates=["date"], index_col="date")["close"]
    g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="D")).ffill().pct_change()
    return r.dropna(), g.dropna()


def to_daily(net: pd.Series) -> pd.Series:
    return net.groupby(net.index.normalize()).sum()


def append_trial(h: int, best: str, verdict: str, log=TRIAL_LOG) -> bool:
    """Append ONE row to '## New trials' (idempotent per id). Returns True if a row was added."""
    lines = Path(log).read_text().splitlines(keepends=True)
    if any(l.startswith(f"| C-h{h} |") for l in lines):
        return False
    start = next(i for i, l in enumerate(lines) if l.strip().lower().startswith("## new trials"))
    last = start
    for i in range(start + 1, len(lines)):
        if lines[i].startswith("|"):
            last = i
        elif lines[i].strip() and last > start:
            break
    row = (f"| C-h{h} | {dt.date.today().isoformat()} | Layer C alt-pool cross-section, h={h}h, LGBM/CatBoost/MLP/blend | "
           f"PIT top-30 Bitget crypto perps hourly | 4 | {best} | {verdict} | reports/layerC_h{h}.md |\n")
    lines.insert(last + 1, row)
    Path(log).write_text("".join(lines))
    return True


def run_horizon(h: int, splits_rng=(0, N_SPLITS_FULL - 1), seeds=SEEDS_FULL, smoke=False, max_coins=None, log=print):
    t_start = time.time()
    root = ROOT / "data" / ("layerC_smoke" if smoke else "layerC")
    out_dir = root / f"h{h}"
    seeds = tuple(seeds)
    full = (not smoke and splits_rng == (0, N_SPLITS_FULL - 1) and seeds == SEEDS_FULL and max_coins is None)
    ds, C, QV, F = build_dataset(h, max_coins)
    ts = pd.DatetimeIndex(np.sort(ds.index.get_level_values("t")[ds["y"].notna().to_numpy()].unique()))
    splits = cpcv_splits(ts, label_horizon=pd.Timedelta(hours=h + 1))
    tvals = ds.index.get_level_values("t")
    row_pos = ts.get_indexer(tvals)  # -1 for labels without a defined target: never train/test
    ts_pos = {"ts": ts, "row_pos": row_pos}
    ctx = book.make_context(C, QV, F, h)
    grid_all = book.grid_labels(ts, h)
    timings: list = []
    tfile = out_dir / "timings.json"
    ids = range(splits_rng[0], splits_rng[1] + 1)
    split_res = {}
    for ii in ids:
        sp = splits[ii]
        feats, slope, preds = run_split(ds, ts_pos, sp, ii, h, out_dir, seeds, timings)
        split_res[ii] = (sp, feats, slope, preds)
        log(f"split {ii} done ({len(feats)} features, slope {slope:.5f}) t={time.time() - t_start:.0f}s")
    old = json.loads(tfile.read_text()) if tfile.exists() else []
    out_dir.mkdir(parents=True, exist_ok=True)
    tfile.write_text(json.dumps(old + timings))
    if not (full or smoke):
        log("partial run (not smoke, not the full 45 splits x 5 seeds): checkpoints written, no card, no trial row")
        return None
    # ---- per-split books
    rows, pieces = [], {c: [] for c in CONFIGS}
    for ii, (sp, feats, slope, preds) in split_res.items():
        test_ts = ts[sp.test_idx]
        grid = book.grid_labels(ts, h, subset=test_ts)
        for c in CONFIGS:
            p = config_pred(preds, c)
            pieces[c].append((p, slope, test_ts))
            nets = book.run_nets(to_wide(p, grid, C.columns), slope, ctx)
            rows.append(dict(config=c, split=ii, sharpe=book.ann_sharpe(nets["base"], h),
                             sharpe_costx2=book.ann_sharpe(nets["costs_x2"], h),
                             sharpe_delay1=book.ann_sharpe(nets["delay1"], h)))
    S = pd.DataFrame(rows)
    # ---- final OOS series per config
    daily, ic = {}, {}
    for c in CONFIGS:
        allp = pd.concat([p for p, _, _ in pieces[c]])
        oos = allp.groupby(level=["t", "coin"]).mean()
        sl = pd.concat([pd.Series(s, index=tt) for _, s, tt in pieces[c]]).groupby(level=0).mean()
        covered = pd.DatetimeIndex(oos.index.get_level_values("t").unique()).sort_values()
        grid = book.grid_labels(ts, h, subset=covered)
        nets = book.run_nets(to_wide(oos, grid, C.columns), sl, ctx)
        daily[c] = to_daily(nets["base"])
        ic[c] = rank_ic(oos, ds["resid"].reindex(oos.index))
    D = pd.DataFrame(daily)
    D.to_parquet(out_dir / "oos_daily.parquet")
    # PBO over every Layer C config run so far (all horizons present under this root)
    allcfg = []
    pbo_files = [out_dir / "oos_daily.parquet"] if h > 24 else sorted(root.glob("h*/oos_daily.parquet"))  # V2-H2: PBO over its own 4 configs
    for f in pbo_files:
        x = pd.read_parquet(f)
        allcfg.append(x.add_prefix(f.parent.name + "_"))
    M = pd.concat(allcfg, axis=1, join="inner").dropna()
    p = pbo_fn(M) if M.shape[1] >= 2 and len(M) >= 32 else {"pbo": float("nan"), "n_combinations": 0}
    # D-031: a split whose book never trades (band blocks everything) has Sharpe 0 (not positive); prereg rules use all 45 splits
    S[["sharpe", "sharpe_costx2", "sharpe_delay1"]] = S[["sharpe", "sharpe_costx2", "sharpe_delay1"]].fillna(0.0)
    med = S.groupby("config").sharpe.median()
    share = S.groupby("config").sharpe.apply(lambda s: float((s.dropna() > 0).mean()))
    med2 = S.groupby("config").sharpe_costx2.median()
    med3 = S.groupby("config").sharpe_delay1.median()
    rules = {c: {"rule1": bool(med[c] > 0), "rule2": bool(share[c] >= 0.6), "rule3": bool(p["pbo"] <= 0.4),
                 "rule4": bool(med2[c] > 0), "rule5": bool(med3[c] > 0)} for c in CONFIGS}
    best = med.idxmax()
    n_pass = sum(all(r.values()) for r in rules.values())
    verdict = f"{n_pass}/4 configs pass rules 1-5 (PBO {p['pbo']:.2f})"
    if not smoke:
        append_trial(h, f"{med[best]:.2f} median split Sharpe ({best})", verdict)
    N = trial_count()
    gh = grid_all[0].hour
    ppy, block = (365, 21) if h <= 24 else (round(8760 / h), 3)  # weekly series: 52 periods/year, ~3-period blocks
    if h <= 24:
        btc, gld = btc_gld_daily(gh)
    else:
        btc, gld = btc_gld_period(D.index, gh, h)
    bench = {"BTC buy-and-hold": btc, "60/40 BTC/GLD": benchmark_60_40(btc, gld.reindex(btc.index).fillna(0.0))}
    md = [f"# Layer C h={h}h {'SMOKE ' if smoke else ''}report", "",
          f"Splits run: {sorted(split_res)} ({len(split_res)}), seeds {list(seeds)}, trial count N = {N}. "
          f"Dates {dt.date.today().isoformat()}.", ""]
    for c in CONFIGS:
        net = D[c].dropna()
        card = {"n_splits": int(S[S.config == c].sharpe.notna().sum()), "median_split_sharpe": float(med[c]),
                "share_splits_positive": float(share[c]), "pbo": p,
                "dsr": deflated_sharpe(net, N, periods_per_year=ppy),
                "spa": {k: spa_test(net, b, mean_block=block) for k, b in bench.items()},
                "bootstrap": bootstrap_report(net, n_paths=10_000, mean_block=block, periods_per_year=ppy),
                "stressed_median_split_sharpe": {"costs_x2": float(med2[c]), "delay_plus_1": float(med3[c])},
                "rules": rules[c]}
        card["pass_all_rules"] = all(rules[c].values())
        md.append(to_markdown(card, f"Layer C h={h} {c}") + f"\nMean rank IC (final OOS): {ic[c]:.4f}\n")
    allt = old + timings
    md += ["## Timing (seconds per fit, mean over fits executed)", "", "| kind | n | mean s |", "|---|---|---|"]
    tdf = pd.DataFrame(allt)
    if len(tdf):
        for k, g in tdf.groupby("kind"):
            md.append(f"| {k} | {len(g)} | {g.seconds.mean():.1f} |")
    md += ["", f"Wall time of this invocation: {time.time() - t_start:.0f}s", ""]
    rep = ROOT / "reports" / ("layerC_smoke" if smoke else f"layerC_h{h}")
    Path(str(rep) + ".md").write_text("\n".join(md))
    S.to_csv(str(rep) + "_splits.csv", index=False)
    return {"S": S, "med": med, "rules": rules, "ic": ic, "pbo": p, "timings": allt, "report": str(rep) + ".md"}
