import numpy as np
import pandas as pd
import pytest

from xsection.layer_c.selection import select_features, time_chunks


def _rows(n_t=3000, n_c=20, seed=0, n_noise=8):
    rng = np.random.default_rng(seed)
    t = pd.date_range("2024-01-01", periods=n_t, freq="h")
    idx = pd.MultiIndex.from_product([t, [f"c{i}" for i in range(n_c)]], names=["t", "coin"])
    d = pd.DataFrame(rng.normal(size=(len(idx), n_noise + 1)), index=idx, columns=["signal"] + [f"n{i}" for i in range(n_noise)])
    d["y"] = d["signal"] * 0.4 + rng.normal(size=len(idx))
    return d


def test_planted_feature_selected_noise_mostly_not():
    d = _rows()
    feats = [c for c in d.columns if c != "y"]
    sel = select_features(d, feats, "y")
    assert "signal" in sel
    assert len([f for f in sel if f.startswith("n")]) <= 2


def test_deterministic():
    d = _rows(n_t=2000)
    feats = [c for c in d.columns if c != "y"]
    assert select_features(d, feats, "y") == select_features(d, feats, "y")


def test_selection_rejects_test_rows():
    d = _rows(n_t=1500, n_c=5)
    feats = [c for c in d.columns if c != "y"]
    test_ts = d.index.get_level_values("t").unique()[:10]
    with pytest.raises(ValueError):
        select_features(d, feats, "y", test_timestamps=test_ts)
    far = pd.date_range("2030-01-01", periods=5, freq="h")
    select_features(d, feats, "y", test_timestamps=far)  # disjoint passes


def test_chunks_contiguous_seven():
    ts = pd.date_range("2024-01-01", periods=100, freq="h")
    ch = time_chunks(ts)
    assert len(ch) == 7 and sum(len(c) for c in ch) == 100
    assert all(a[-1] < b[0] for a, b in zip(ch[:-1], ch[1:]))
