"""T4.2 tests: no look-ahead in the trend signal, weekly rebalance dates, hysteresis, non-Hyperliquid borrow on shorts only."""
import numpy as np
import pandas as pd

from trend import adapter, layer_b as B
from validation.costs import CostModel


def _prices(n=400, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=n)
    return pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0.0005, 0.02, (n, 3)), axis=0)), index=idx, columns=["A", "B", "C"])


def test_signal_uses_only_prices_up_to_t_minus_5():
    P = _prices()
    s = B.trend_signal(P)
    t = 350
    P2 = P.copy()
    P2.iloc[t - 4:] *= np.random.default_rng(1).uniform(0.5, 2.0, size=P2.iloc[t - 4:].shape)  # change rows t-4 .. end
    s2 = B.trend_signal(P2)
    assert np.allclose(s.iloc[:t + 1].to_numpy(), s2.iloc[:t + 1].to_numpy(), equal_nan=True)
    P3 = P.copy()
    P3.iloc[t - 5] *= 1.5  # row t-5 itself does matter
    assert not np.allclose(s.iloc[t].to_numpy(), B.trend_signal(P3).iloc[t].to_numpy())
    assert s.iloc[:257].isna().all().all() and s.iloc[262:].notna().all().all()  # needs 5 + 252 prior rows


def test_weekly_rebalance_is_last_trading_day_of_week():
    idx = pd.bdate_range("2024-01-01", "2024-03-31").drop(pd.Timestamp("2024-03-29"))  # Good Friday closed
    we = B.week_ends(idx)
    assert (we.dayofweek == 4).sum() == len(we) - 1  # all Fridays except the holiday week
    assert pd.Timestamp("2024-03-28") in we and pd.Timestamp("2024-03-29") not in we
    assert all(idx[idx.to_period("W") == d.to_period("W")].max() == d for d in we)


def test_hysteresis_skips_changes_below_25pct_of_target():
    dates = pd.DatetimeIndex(["2024-01-05", "2024-01-12", "2024-01-19", "2024-01-26"])
    tgt = pd.DataFrame({"X": [0.10, 0.11, 0.14, -0.10]}, index=dates)
    h = B.hysteresis_path(tgt, dates)["X"].tolist()
    # 0.10 (from 0: trade); 0.11 (|0.01| < 0.25*0.11 skip -> 0.10); 0.14 (0.04 >= 0.035 trade); -0.10 (trade)
    assert h == [0.10, 0.10, 0.14, -0.10]


def test_borrow_applies_to_shorts_only_and_crwv_rate():
    cm = CostModel({"CRWV": "other", "MU": "other", "BTC": "hyperliquid"}, periods_per_year=252)
    idx = pd.bdate_range("2024-01-01", periods=2)
    w = pd.DataFrame({"CRWV": [-0.1, -0.1], "MU": [-0.1, 0.1], "BTC": [-0.1, -0.1]}, index=idx)
    c = cm.costs(w, w.shift(1), 0.0, 1e12)
    assert np.isclose(c["borrow"].iloc[0], 0.1 * 0.03 / 252 + 0.1 * 0.005 / 252)  # BTC (Hyperliquid) never pays borrow
    assert np.isclose(c["borrow"].iloc[1], 0.1 * 0.03 / 252)                       # MU long: no borrow
    wl = w.abs()
    assert cm.costs(wl, wl.shift(1), 0.0, 1e12)["borrow"].abs().sum() == 0


def test_adapter_schema_basket():
    P = _prices(500)
    W, sig, dates = B.basket_weights(P)
    df = adapter.to_signals(sig)
    assert list(df.columns) == ["timestamp", "asset", "signal", "confidence"] and len(df) > 0
    assert df.signal.abs().max() <= 1.0
