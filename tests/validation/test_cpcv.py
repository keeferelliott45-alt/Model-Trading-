import numpy as np
import pandas as pd

from validation.cpcv import cpcv_paths, cpcv_splits


def _ts(n=500):
    return pd.date_range("2020-01-01", periods=n, freq="D")


def test_45_splits_no_overlap():
    ts = _ts()
    sp = cpcv_splits(ts, pd.Timedelta(days=5))
    assert len(sp) == 45
    for s in sp:
        assert len(np.intersect1d(s.train_idx, s.test_idx)) == 0
        assert len(s.test_groups) == 2


def test_purge_rule_random_horizons():
    ts = _ts()
    rng = np.random.default_rng(0)
    for h in rng.integers(1, 40, size=5):
        h = pd.Timedelta(days=int(h))
        emb = pd.Timedelta(days=3)
        groups = np.array_split(np.arange(len(ts)), 10)
        for s in cpcv_splits(ts, h, embargo=emb)[::7]:
            for i in s.train_idx:
                for g in s.test_groups:
                    first, last = ts[groups[g][0]], ts[groups[g][-1]]
                    assert not (ts[i] <= last + h and ts[i] + h >= first)
                    assert not (last < ts[i] <= last + emb)


def test_purge_is_tight():
    # a train point just outside the rule must be retained
    ts = _ts()
    h = pd.Timedelta(days=4)
    emb = pd.Timedelta(days=2)
    s = [x for x in cpcv_splits(ts, h, embargo=emb) if x.test_groups == (3, 7)][0]
    groups = np.array_split(np.arange(len(ts)), 10)
    first3 = groups[3][0]
    last3 = groups[3][-1]
    assert (first3 - 5) in s.train_idx and (first3 - 4) not in s.train_idx
    assert (last3 + 5) in s.train_idx and (last3 + 4) not in s.train_idx


def test_default_embargo():
    ts = _ts(1000)
    s = cpcv_splits(ts, pd.Timedelta(0), )[0]
    # default embargo = 0.01 * span ~ 10 days
    groups = np.array_split(np.arange(1000), 10)
    last = groups[s.test_groups[1]][-1]
    nxt = last + 1
    if nxt < 1000 and nxt not in s.test_idx:
        assert nxt not in s.train_idx


def test_each_timestamp_in_9_test_sets():
    ts = _ts()
    cnt = np.zeros(len(ts), int)
    for s in cpcv_splits(ts, pd.Timedelta(days=2)):
        cnt[s.test_idx] += 1
    assert (cnt == 9).all()


def test_paths():
    sp = cpcv_splits(_ts(), pd.Timedelta(days=2))
    paths = cpcv_paths(sp)
    assert len(paths) == 9
    used = set()
    for p in paths:
        assert sorted(g for g, _ in p) == list(range(10))
        for g, si in p:
            assert g in sp[si].test_groups
            assert (g, si) not in used
            used.add((g, si))
    assert len(used) == 90


def test_purge_after_test_span_without_embargo():
    ts = _ts()
    h = pd.Timedelta(days=6)
    s = [x for x in cpcv_splits(ts, h, embargo=pd.Timedelta(0)) if x.test_groups == (2, 6)][0]
    last = np.array_split(np.arange(len(ts)), 10)[2][-1]
    for k in range(1, 7):
        assert (last + k) not in s.train_idx
    assert (last + 7) in s.train_idx
