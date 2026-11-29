"""Smoke tests: connector modules import and their paths point inside the repo. No network."""
from pathlib import Path

from connectors.collectors import bars, coinmetrics_daily, funding_hist, snapshots  # noqa: F401
from connectors.sources import funding_connector, macro, price_connector  # noqa: F401
from connectors.store import db

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data"


def _under(path: Path, parent: Path) -> bool:
    return Path(path).resolve().is_relative_to(parent.resolve())


def test_collector_outputs_under_data():
    assert _under(bars.OUT, DATA)
    assert _under(funding_hist.OUT, DATA)
    assert _under(coinmetrics_daily.OUT, DATA)


def test_store_paths_under_data():
    assert _under(db.DB_PATH, DATA)
    assert _under(db.RAW, DATA)


def test_macro_cache_is_repo_cache():
    assert Path(macro.CACHE).resolve() == (REPO / "cache").resolve()
