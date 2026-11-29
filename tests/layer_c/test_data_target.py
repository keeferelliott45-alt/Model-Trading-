import numpy as np
import pandas as pd

from xsection.layer_c.data import funding_panel
from xsection.layer_c.target import target


def _panel(n=400, k=6, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01", periods=n, freq="h", name="t")
    C = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (n, k)), axis=0)), index=idx, columns=list("ABCDEF"))
    uni = pd.DataFrame(True, index=idx, columns=C.columns)
    uni.loc[idx[50:], "F"] = False
    uni.loc[:idx[10], "E"] = False
    return C, uni


def test_target_uses_only_t1_and_t1_plus_h():
    C, uni = _panel()
    h = 6
    y, resid, fwd = target(C, uni, h)
    t = C.index[100]
    exp = np.log(C.iloc[100 + 1 + h]) - np.log(C.iloc[100 + 1])
    assert np.allclose(fwd.loc[t].to_numpy(), exp.to_numpy())
    # altering closes at t, t+2..t+h and beyond t+1+h must not change y at t
    C2 = C.copy()
    C2.iloc[100] *= 3
    C2.iloc[102:107] *= 2
    C2.iloc[108:] *= 5
    y2, _, _ = target(C2, uni, h)
    assert np.allclose(y2.loc[t].to_numpy(), y.loc[t].to_numpy(), equal_nan=True)
    # altering the close at t+1 does change it
    C3 = C.copy()
    C3.iloc[101, 0] *= 1.5
    y3, _, _ = target(C3, uni, h)
    assert not np.allclose(y3.loc[t].to_numpy(), y.loc[t].to_numpy(), equal_nan=True)


def test_residuals_sum_to_zero_ranks_bounded_nonmembers_nan():
    C, uni = _panel()
    y, resid, _ = target(C, uni, 6)
    ok = resid.notna().any(axis=1)
    assert np.allclose(resid[ok].sum(axis=1), 0.0, atol=1e-12)
    assert y.min().min() >= -0.5 and y.max().max() <= 0.5
    assert y[~uni].isna().all().all() and resid[~uni].isna().all().all()
    t = C.index[200]
    assert np.isnan(y.loc[t, "F"]) and y.loc[t].drop("F").notna().all()
    # tail without a full forward window is NaN
    assert y.iloc[-7:].isna().all().all()


def test_funding_panel_precedence_and_ffill(tmp_path):
    (tmp_path / "funding").mkdir()
    (tmp_path / "funding_bitget").mkdir()
    idx = pd.date_range("2024-01-01", periods=48, freq="h")
    hl = pd.DataFrame({"fundingRate": 0.001}, index=idx[10:30]); hl.index.name = "time"
    hl.to_parquet(tmp_path / "funding" / "A.parquet")
    bidx = pd.date_range("2024-01-01", periods=6, freq="8h")
    bg = pd.DataFrame({"fundingRate": 0.008}, index=bidx); bg.index.name = "fundingTime"
    bg.to_parquet(tmp_path / "funding_bitget" / "A.parquet")
    bg.to_parquet(tmp_path / "funding_bitget" / "B.parquet")
    F = funding_panel(idx, ["A", "B", "Z"], funding_dir=tmp_path)
    assert F.loc[idx[15], "A"] == 0.001            # Hyperliquid wins
    assert np.isclose(F.loc[idx[2], "A"], 0.001)   # bitget 0.008/8 ffilled
    assert np.isclose(F.loc[idx[0], "B"], 0.001)
    assert np.isclose(F.loc[idx[7], "B"], 0.001)
    assert F["Z"].isna().all()
