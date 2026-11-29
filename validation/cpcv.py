"""Combinatorial purged cross-validation (Lopez de Prado). Groups are contiguous near-equal blocks (np.array_split)."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from math import comb

import numpy as np
import pandas as pd


@dataclass
class Split:
    train_idx: np.ndarray
    test_idx: np.ndarray
    test_groups: tuple


def cpcv_splits(timestamps, label_horizon, n_groups=10, k_test=2, embargo=None):
    ts = pd.DatetimeIndex(timestamps)
    n = len(ts)
    if embargo is None:
        embargo = max(pd.Timedelta(days=1), 0.01 * (ts[-1] - ts[0]))
    label_horizon = pd.Timedelta(label_horizon)
    embargo = pd.Timedelta(embargo)
    groups = np.array_split(np.arange(n), n_groups)
    splits = []
    for combo in combinations(range(n_groups), k_test):
        test_idx = np.concatenate([groups[g] for g in combo])
        keep = np.ones(n, dtype=bool)
        keep[test_idx] = False
        for g in combo:
            first, last = ts[groups[g][0]], ts[groups[g][-1]]
            # purge: label window [t_i, t_i + h] intersects the test labels' span [first, last + h] (D-023)
            purge = (ts <= last + label_horizon) & (ts + label_horizon >= first)
            emb = (ts > last) & (ts <= last + embargo)
            keep &= ~(purge | emb)
        splits.append(Split(np.where(keep)[0], np.sort(test_idx), tuple(combo)))
    return splits


def cpcv_paths(splits, n_groups=10, k_test=2):
    """Assign each (group, split) pair to exactly one path; every path covers each group once."""
    n_paths = comb(n_groups, k_test) * k_test // n_groups
    by_group = {g: [i for i, s in enumerate(splits) if g in s.test_groups] for g in range(n_groups)}
    paths = [[] for _ in range(n_paths)]
    for g in range(n_groups):
        for p, si in enumerate(by_group[g]):
            paths[p].append((g, si))
    return paths
