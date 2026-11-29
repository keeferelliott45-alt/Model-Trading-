import numpy as np
import pandas as pd

from validation.cpcv import cpcv_splits
from validation.report_card import split_sharpes


def test_split_sharpes_known_values():
    idx = pd.date_range("2020-01-01", periods=400, freq="D")
    net = pd.Series(np.where(np.arange(400) % 2 == 0, 0.02, 0.0), index=idx)
    sp = cpcv_splits(idx, pd.Timedelta(days=1))
    ss = split_sharpes(net, sp, idx, 365)
    assert len(ss) == 45 and (ss > 0).all()
    v = net.to_numpy()[sp[0].test_idx]
    assert abs(ss[0] - v.mean() / v.std(ddof=1) * np.sqrt(365)) < 1e-12
