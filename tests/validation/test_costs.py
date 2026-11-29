import numpy as np
import pandas as pd

from validation.costs import CostModel

IDX = pd.RangeIndex(3)
COLS = ["H", "O", "CRWV"]
W = pd.DataFrame([[0.5, -0.2, -0.1], [0.3, 0.1, -0.3], [0.0, -0.4, 0.2]], index=IDX, columns=COLS)
PREV = W.shift(1)
SIG = pd.DataFrame(0.02, index=IDX, columns=COLS)
ADV = pd.DataFrame([[1e7, 2e6, 5e5]] * 3, index=IDX, columns=COLS)
FUND = pd.DataFrame([[0.0001, 0.5, 0.5], [-0.0002, 0.5, 0.5], [0.0003, 0.5, 0.5]], index=IDX, columns=COLS)
CM = CostModel({"H": "hyperliquid", "O": "other", "CRWV": "other"})


def test_fee():
    c = CM.costs(W, PREV, SIG, ADV)
    # period0: prev NaN -> 0: |.5|*9.5 + .2*5 + .1*5 (bps)
    assert abs(c.fee[0] - (0.5 * 9.5 + 0.2 * 5 + 0.1 * 5) / 1e4) < 1e-9
    assert abs(c.fee[1] - (0.2 * 9.5 + 0.3 * 5 + 0.2 * 5) / 1e4) < 1e-9
    assert abs(c.fee[2] - (0.3 * 9.5 + 0.5 * 5 + 0.5 * 5) / 1e4) < 1e-9


def test_slippage():
    c = CM.costs(W, PREV, SIG, ADV)
    want1 = 0.2 * 0.02 * np.sqrt(0.2 * 1e5 / 1e7) + 0.3 * 0.02 * np.sqrt(0.3 * 1e5 / 2e6) + 0.2 * 0.02 * np.sqrt(0.2 * 1e5 / 5e5)
    assert abs(c.slippage[1] - want1) < 1e-9
    want0 = 0.5 * 0.02 * np.sqrt(0.5 * 1e5 / 1e7) + 0.2 * 0.02 * np.sqrt(0.2 * 1e5 / 2e6) + 0.1 * 0.02 * np.sqrt(0.1 * 1e5 / 5e5)
    assert abs(c.slippage[0] - want0) < 1e-9


def test_funding_and_borrow():
    c = CM.costs(W, PREV, SIG, ADV, funding=FUND)
    assert np.allclose(c.funding, [0.5 * 0.0001, 0.3 * -0.0002, 0.0], atol=1e-12)
    # borrow: other assets only; shorts: p0 .2 (O @0.5%) + .1 (CRWV @3%); p1 .3 CRWV; p2 .4 O
    assert abs(c.borrow[0] - (0.2 * 0.005 + 0.1 * 0.03) / 365) < 1e-12
    assert abs(c.borrow[1] - (0.3 * 0.03) / 365) < 1e-12
    assert abs(c.borrow[2] - (0.4 * 0.005) / 365) < 1e-12
    assert np.allclose(c.total, c[["fee", "slippage", "funding", "borrow"]].sum(axis=1))
    assert (CM.costs(W, PREV, SIG, ADV).funding == 0).all()


def test_multiplier():
    a = CM.costs(W, PREV, SIG, ADV, funding=FUND)
    b = CM.costs(W, PREV, SIG, ADV, funding=FUND, multiplier=2.0)
    assert np.allclose(b.values, 2 * a.values, atol=1e-15)
