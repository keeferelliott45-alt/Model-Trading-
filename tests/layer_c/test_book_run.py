import json

import numpy as np
import pandas as pd

from xsection.layer_c import book, run
from xsection.layer_c.book import BAND, band_weights, period_returns, target_weights


def test_target_weights_dollar_neutral_gross_one():
    rng = np.random.default_rng(0)
    z = rng.normal(size=12)
    z = (z - z.mean()) / z.std()
    w = target_weights(z)
    assert abs(w.sum()) < 1e-12 and abs(np.abs(w).sum() - 1) < 1e-12
    assert abs(w[w > 0].sum() - 0.5) < 1e-12 and abs(w[w < 0].sum() + 0.5) < 1e-12
    # book before the band (huge slope => every change passes the band)
    P = rng.normal(size=(5, 12))
    W = band_weights(P, 1e6)  # flat start: first rebalance equals the target weights
    assert abs(W[0].sum()) < 1e-12 and abs(np.abs(W[0]).sum() - 1) < 1e-12
    for p in P:
        zz = (p - p.mean()) / p.std()
        tw = target_weights(zz)
        assert abs(tw.sum()) < 1e-12 and abs(np.abs(tw).sum() - 1) < 1e-12


def test_band_blocks_small_alpha_and_universe_exit_trades():
    rng = np.random.default_rng(1)
    P = rng.normal(size=(3, 10))
    # slope 0.001 -> alpha = 0.001*|z| < 38 bps for |z|<3.8: nothing ever trades
    assert np.allclose(band_weights(P, 0.001), 0.0)
    W = band_weights(P, 0.01)  # alpha 0.01*|z| > 0.0038 for |z|>0.38: bigger moves trade, tiny ones are held
    assert np.abs(W[0]).sum() > 0.5
    # asset leaves the universe at t=1 (NaN prediction) -> goes to 0 even if its alpha would not clear the band
    P2 = P.copy()
    P2[1, 0] = np.nan
    W2 = band_weights(P2, 0.01)
    assert W2[1, 0] == 0.0
    assert BAND == 0.0038


def test_band_holds_when_change_alpha_below_threshold():
    # two rows: second row's target differs only slightly for asset 0 -> z change small, but alpha test uses z_i not dz
    P = np.array([[3.0, 2.0, 1.0, -1.0, -2.0, -3.0], [3.0, 2.0, 1.0, -1.0, -2.0, -3.0]])
    W = band_weights(P, 0.0038 / 1.2)  # |z|<=1.2 blocked, only z=+-1.34.. (assets at the extremes) trade
    z = (P[0] - P[0].mean()) / P[0].std()
    expected_trade = (0.0038 / 1.2) * np.abs(z) > 0.0038
    assert np.array_equal(W[0] != 0, expected_trade)
    assert np.array_equal(W[1], W[0])


def test_period_returns_embed_one_hour_delay():
    idx = pd.date_range("2024-01-01", periods=60, freq="h")
    C = pd.DataFrame({"A": np.arange(1.0, 61.0)}, index=idx)
    R = period_returns(C, 6, 1)
    t = idx[10]
    assert np.isclose(R.loc[t, "A"], C.iloc[17, 0] / C.iloc[11, 0] - 1)
    R2 = period_returns(C, 6, 2)
    assert np.isclose(R2.loc[t, "A"], C.iloc[18, 0] / C.iloc[12, 0] - 1)
    F = pd.DataFrame({"A": np.arange(60.0)}, index=idx)
    fw = book.funding_window(F, 6, 1)
    assert fw.loc[t, "A"] == F.iloc[12:18, 0].sum()  # stamps t+2 .. t+h+1


def test_grid_and_blocks_gap_resets():
    ts = pd.date_range("2024-01-01", periods=100, freq="h")
    g = book.grid_labels(ts, 6)
    assert (g[1:] - g[:-1] == pd.Timedelta(hours=6)).all() and g[0] == ts[0]
    sub = book.grid_labels(ts, 6, subset=ts[(np.arange(100) < 30) | (np.arange(100) >= 60)])
    assert len(book._blocks(sub, 6)) == 2


def test_checkpoint_resume_skips_existing(tmp_path):
    calls = []

    def fit():
        calls.append(1)
        idx = pd.MultiIndex.from_tuples([(pd.Timestamp("2024-01-01"), "A")], names=["t", "coin"])
        return pd.Series([0.5], index=idx)

    p = tmp_path / "x.parquet"
    s1, fitted1 = run.ckpt_load_or_fit(p, fit)
    s2, fitted2 = run.ckpt_load_or_fit(p, fit)
    assert fitted1 and not fitted2 and len(calls) == 1 and s1.iloc[0] == s2.iloc[0]


def test_run_split_resume_mock_models(tmp_path):
    ts = pd.date_range("2024-01-01", periods=140, freq="h")
    idx = pd.MultiIndex.from_product([ts, ["a", "b", "c"]], names=["t", "coin"])
    rng = np.random.default_rng(0)
    ds = pd.DataFrame({"f1": rng.normal(size=len(idx)), "f2": rng.normal(size=len(idx))}, index=idx)
    ds["y"] = rng.uniform(-0.5, 0.5, len(idx))
    ds["resid"] = ds["y"] * 0.01
    from validation.cpcv import cpcv_splits
    sp = cpcv_splits(ts, pd.Timedelta(hours=7), n_groups=10, k_test=2, embargo=pd.Timedelta(hours=2))[0]
    ts_pos = {"ts": ts, "row_pos": ts.get_indexer(idx.get_level_values("t"))}
    calls = {"fit": 0, "sel": 0}

    def fit(m, s, X, y, Xt):
        calls["fit"] += 1
        return np.full(len(Xt), float(s))

    def sel(train_rows, feats, tc, test_timestamps=None):
        calls["sel"] += 1
        assert not set(train_rows.index.get_level_values("t")) & set(test_timestamps)
        return ["f1"]

    kw = dict(fit_fn=fit, select_fn=sel, slope_fn=lambda tr, f, h: 0.01)
    feats, slope, preds = run.run_split(ds, ts_pos, sp, 0, 6, tmp_path, (0, 1), [], **kw)
    assert calls == {"fit": 6, "sel": 1} and len(preds) == 6 and slope == 0.01
    assert json.loads((tmp_path / "split00_features.json").read_text()) == ["f1"]
    run.run_split(ds, ts_pos, sp, 0, 6, tmp_path, (0, 1), [], **kw)
    assert calls == {"fit": 6, "sel": 1}  # fully resumed
    tr = set(ds.index.get_level_values("t")[np.isin(ts_pos["row_pos"], sp.train_idx)])
    te = set(preds[("lgbm", 0)].index.get_level_values("t"))
    assert not tr & te


def test_append_trial_idempotent(tmp_path):
    f = tmp_path / "TL.md"
    f.write_text("## Old\n| a |\n\n## New trials (append below)\n| id | date |\n|---|---|\n\n_note_\n")
    assert run.append_trial(24, "0.1 (blend)", "ok", log=f)
    assert not run.append_trial(24, "0.1 (blend)", "ok", log=f)
    lines = f.read_text().splitlines()
    i = [k for k, l in enumerate(lines) if l.startswith("| C-h24")]
    assert len(i) == 1 and lines[i[0] - 1].startswith("|---")
