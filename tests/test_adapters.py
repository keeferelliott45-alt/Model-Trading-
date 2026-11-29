import numpy as np
import pandas as pd

from stack.schema import COLUMNS
from factors.adapter import to_signals as factors_sig
from trend.adapter import to_signals as trend_sig
from xsection.adapter import to_signals as xsec_sig


def _common(out, expected_ts):
    assert tuple(out.columns) == COLUMNS
    assert isinstance(out["timestamp"].dtype, pd.DatetimeTZDtype)
    assert str(out["timestamp"].dt.tz) == "UTC"
    assert sorted(out["timestamp"].unique()) == sorted(pd.DatetimeIndex(expected_ts).tolist())
    assert out["confidence"].between(0, 1).all()


def test_factors_adapter():
    idx = pd.to_datetime(["2024-01-01 00:00", "2024-01-01 01:00", "2024-01-01 02:00"])
    w = pd.DataFrame({"BTC": [0.2, 0.0, -0.1], "ETH": [-0.4, 1e-12, 0.3],
                      "SOL": [0.1, 0.0, 0.0], "ADA": [0.0, 0.5, -0.3]}, index=idx)
    out = factors_sig(w)
    exp = pd.to_datetime(["2024-01-01 01:00", "2024-01-01 02:00", "2024-01-01 03:00"], utc=True)
    _common(out, exp)
    # zero / ~zero weights dropped
    assert len(out) == 3 + 1 + 3
    r = out[(out.timestamp == exp[0]) & (out.asset == "ETH")].iloc[0]
    assert r.signal == -0.4 and abs(r.confidence - 1.0) < 1e-12
    r = out[(out.timestamp == exp[0]) & (out.asset == "BTC")].iloc[0]
    assert abs(r.confidence - 0.5) < 1e-12
    assert (out.groupby("timestamp")["confidence"].max() == 1.0).all()


def test_trend_adapter():
    idx = pd.to_datetime(["2024-01-31", "2024-02-29", "2024-03-31"])
    sig = pd.DataFrame({"SPY": [1.0, -1.0, 1.0], "GLD": [np.nan, 1.0, -1.0],
                        "BTC": [np.nan, np.nan, 1.0]}, index=idx)
    out = trend_sig(sig)
    _common(out, pd.DatetimeIndex(idx).tz_localize("UTC"))
    assert len(out) == 6
    assert set(out["signal"]) == {1.0, -1.0}
    assert (out["confidence"] == 1.0).all()
    r = out[(out.timestamp == pd.Timestamp("2024-02-29", tz="UTC")) & (out.asset == "SPY")].iloc[0]
    assert r.signal == -1.0


def test_xsection_adapter():
    dates = pd.to_datetime(["2024-01-01 00:00", "2024-01-01 01:00", "2024-01-01 02:00"])
    rows = []
    for d, vals in zip(dates[:2], [[0.1, 0.2, 0.3, 0.4, 0.5], [1.0, -1.0, 0.0, 2.0, np.nan]]):
        for c, v in zip(["A", "B", "C", "D", "E"], vals):
            rows.append((d, c, v))
    rows += [(dates[2], "A", 0.1), (dates[2], "B", 0.2)]  # only 2 coins -> dropped
    out = xsec_sig(pd.DataFrame(rows, columns=["date", "coin", "pred"]))
    exp = pd.to_datetime(["2024-01-01 01:00", "2024-01-01 02:00"], utc=True)
    _common(out, exp)
    first = out[out.timestamp == exp[0]].set_index("asset")
    assert abs(first["signal"].mean()) < 1e-12 and abs(first["signal"].std(ddof=1) - 1) < 1e-12
    assert first.loc["E", "signal"] > first.loc["A", "signal"]
    assert (out.groupby("timestamp")["confidence"].max() > 0).all()
    assert len(out[out.timestamp == exp[1]]) == 4  # NaN pred dropped
