"""Synthetic acceptance of the harness (T2.8): planted edge passes, pure noise is rejected. Uses the full 2,000 x 20 panel (seed 7, ~6 s)."""
import pytest

from scripts.harness_acceptance import run_acceptance


@pytest.fixture(scope="module")
def res():
    return run_acceptance(n_days=2000, n_assets=20, seed=7, n_boot=10_000)


def test_planted_edge_passes(res):
    e = res["planted_edge"]
    assert all(e["rules"][f"rule{i}"] for i in range(1, 6)), e["rules"]
    assert all(v["p_consistent"] < 0.05 for v in e["spa"].values())
    assert e["dsr"]["dsr"] >= 0.95


def test_noise_dsr_and_spa_reject(res):
    n = res["noise"]
    assert n["dsr"]["dsr"] < 0.95
    assert all(v["p_consistent"] > 0.1 for v in n["spa"].values())


def test_noise_pbo_in_range(res):
    assert 0.3 <= res["noise"]["pbo"]["pbo"] <= 0.7
