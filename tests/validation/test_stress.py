import numpy as np
import pandas as pd

from validation.costs import CostModel
from validation.stress import run_book, stress_suite

IDX = pd.date_range("2017-06-01", "2025-01-31", freq="D")
COLS = ["A", "B"]
rng = np.random.default_rng(0)
W = pd.DataFrame(rng.normal(0, 0.3, (len(IDX), 2)), index=IDX, columns=COLS)
R = pd.DataFrame(rng.normal(0, 0.02, (len(IDX), 2)), index=IDX, columns=COLS)
CM = CostModel({"A": "hyperliquid", "B": "other"})
KW = dict(sigma_daily=0.02, adv_usd=1e7)


def test_delay_shifts_one_bar():
    a = run_book(W, R, CM, **KW, delay=1)
    b = run_book(W, R, CM, **KW, delay=2)
    manual = (W.shift(1).fillna(0) * R).sum(axis=1)
    assert np.allclose(a.gross, manual)
    assert np.allclose(b.gross, (W.shift(2).fillna(0) * R).sum(axis=1))
    # exposure: a single weight at row 5 shows up at row 5+delay
    w = W * 0
    w.iloc[5] = [1.0, 0.0]
    r = R * 0 + 0.01
    assert run_book(w, r, CM, **KW, delay=1).gross.iloc[6] == 0.01
    assert run_book(w, r, CM, **KW, delay=1).gross.iloc[5] == 0.0
    assert run_book(w, r, CM, **KW, delay=2).gross.iloc[7] == 0.01


def test_cost_x2_exact():
    a = run_book(W, R, CM, **KW)
    b = run_book(W, R, CM, **KW, cost_multiplier=2.0)
    assert np.allclose(b.costs, 2 * a.costs, rtol=1e-12, atol=0)
    assert np.allclose(a.net, a.gross - a.costs)


def test_spreads_x3_only_high_dvol():
    dvol = pd.Series(rng.random(len(IDX)), index=IDX)
    hi = dvol > dvol.quantile(0.9)
    base = run_book(W, R, CM, **KW)
    sp = run_book(W, R, CM, **KW, spread_mult=1 + 2 * hi.astype(float))
    pos = W.shift(1).fillna(0)
    fee = CM.costs(pos, pos.shift(1), 0.02, 1e7)["fee"]
    diff = sp.costs - base.costs
    assert np.allclose(diff[hi], 2 * fee[hi])
    assert np.allclose(diff[~hi], 0)
    assert (sp.gross == base.gross).all()


def test_suite_rows_and_windows():
    dvol = pd.Series(rng.random(len(IDX)), index=IDX)
    s = stress_suite(W, R, CM, **KW, dvol=dvol)
    assert list(s.index) == ["base", "costs_x2", "delay_plus_1", "carve_2018", "carve_mar2020", "carve_2022", "carve_2024", "spreads_x3"]
    assert s.loc["carve_2018", "n_periods"] == 365
    assert s.loc["carve_mar2020", "n_periods"] == len(pd.date_range("2020-02-15", "2020-04-30"))
    assert s.loc["carve_2022", "n_periods"] == len(pd.date_range("2022-05-01", "2022-12-31"))
    assert s.loc["carve_2024", "n_periods"] == 366
    short = stress_suite(W.loc["2020":], R.loc["2020":], CM, **KW)
    assert np.isnan(short.loc["carve_2018", "sharpe"]) and short.loc["carve_2018", "n_periods"] == 0
