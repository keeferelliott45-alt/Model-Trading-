"""Layer C runner. Example smoke: python3 scripts/run_layer_c.py --h 24 --splits 0-1 --seeds 0-0 --smoke"""
import argparse
import os
import sys
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "2")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from xsection.layer_c.run import run_horizon  # noqa: E402


def _rng(s):
    a, _, b = s.partition("-")
    return int(a), int(b or a)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--h", type=int, required=True, choices=[6, 12, 24, 168])
    ap.add_argument("--splits", default="0-44")
    ap.add_argument("--seeds", default="0-4")
    ap.add_argument("--max-coins", type=int, default=None)
    ap.add_argument("--smoke", action="store_true", help="write to data/layerC_smoke and reports/layerC_smoke.md; no TRIAL_LOG row")
    a = ap.parse_args()
    s0, s1 = _rng(a.splits)
    d0, d1 = _rng(a.seeds)
    run_horizon(a.h, (s0, s1), tuple(range(d0, d1 + 1)), a.smoke, a.max_coins, log=lambda m: print(m, flush=True))
