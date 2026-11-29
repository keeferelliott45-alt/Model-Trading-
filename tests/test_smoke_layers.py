"""Smoke tests: layer modules import cleanly and the shared hysteresis rule behaves as specified."""
import importlib

import pandas as pd
import pytest

from factors.portfolio_core import hysteresis_target

MODULES = [
    "research.archive.grid",
    "research.archive.regime",
    "trend.tsmom",
    "factors.portfolio_core",
    "factors.v2_backtest",
    "factors.v2_daily_backtest",
    "xsection.hourly",
    "stack.schema",
]


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name):
    assert importlib.import_module(name) is not None


def _coins():
    return [f"c{i:02d}" for i in range(20)]


def _scores():
    # c00 has the highest score, c19 the lowest; ranks are distinct
    coins = _coins()
    return pd.Series([float(20 - i) for i in range(20)], index=coins)


def test_hysteresis_flat_start_top5_long_bottom5_short():
    s = _scores()
    prev = pd.Series(0.0, index=s.index)
    w = hysteresis_target(s, prev)
    coins = _coins()
    assert (w > 0).sum() == 5 and (w < 0).sum() == 5
    assert set(w[w > 0].index) == set(coins[:5])
    assert set(w[w < 0].index) == set(coins[-5:])
    assert (w[w > 0] == 0.2).all() and (w[w < 0] == -0.2).all()


def test_hysteresis_keeps_long_inside_band():
    s = _scores()
    coins = _coins()
    prev = pd.Series(0.0, index=s.index)
    prev[coins[7]] = 0.2  # new rank 8 from top, inside k + band = 9
    w = hysteresis_target(s, prev)
    assert w[coins[7]] == 0.2
