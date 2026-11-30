import numpy as np
import pandas as pd
import pytest

from factors import layer_d, v2_backtest as v2
from stack.schema import validate_signals
from validation.cpcv import cpcv_splits

START = "2026-03-01"


@pytest.fixture(scope="module")
def small():
    return v2.backtest(top_n=30, start=START).attrs["weights"]


def test_weights_equal_backtest(monkeypatch, small):
    orig = v2.backtest
    monkeypatch.setattr(v2, "backtest", lambda **kw: orig(start=START, **kw))
    for cfg, only in layer_d.CONFIGS.items():
        got = layer_d.weights(cfg)
        ref = orig(top_n=30, start=START, only=only).attrs["weights"]
        pd.testing.assert_frame_equal(got, ref)


def test_signals_validate(small):
    s = layer_d.signals("5factor", small)
    validate_signals(s, "D_factors")
    assert len(s) > 0


def test_period_returns_embed_one_hour_offset():
    idx = pd.date_range("2026-01-01", periods=80, freq="h")
    C = pd.DataFrame({"A": np.arange(80, dtype=float) + 100.0}, index=idx)
    t = idx[[0, 24]]
    R = layer_d.period_returns(C, t, 1)
    assert R.loc[idx[0], "A"] == pytest.approx(C.iloc[25, 0] / C.iloc[1, 0] - 1)
    R2 = layer_d.period_returns(C, t, 2)
    assert R2.loc[idx[0], "A"] == pytest.approx(C.iloc[26, 0] / C.iloc[2, 0] - 1)


def test_flat_split_sharpe_zero():
    ts = pd.date_range("2024-01-01", periods=400, freq="D")
    net = pd.Series(0.0, index=ts)
    sp = cpcv_splits(ts, label_horizon=pd.Timedelta(hours=25))
    ss = layer_d.split_sharpes_d(net, sp, ts)
    assert len(ss) == 45 and (ss == 0).all()
