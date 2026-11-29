"""Layer B adapter: tsmom direction -> shared signal schema (pure, no I/O)."""
import pandas as pd

from stack.schema import validate_signals


def to_signals(sig: pd.DataFrame) -> pd.DataFrame:
    """sig from trend/tsmom.py::run(): index = month-end dates (naive), columns = tickers, values +/-1 or NaN.
    Timestamp = that date's close, 00:00 UTC. Sizing lives in W and is deliberately not part of the signal."""
    s = sig.copy()
    s.index = pd.DatetimeIndex(s.index).tz_localize("UTC")
    s.index.name = "timestamp"
    s.columns.name = "asset"
    long = s.stack().rename("signal").reset_index()
    long = long.dropna(subset=["signal"])
    long["asset"] = long["asset"].astype(str)
    long["signal"] = long["signal"].astype(float)
    long["confidence"] = 1.0
    return validate_signals(long[["timestamp", "asset", "signal", "confidence"]], "B_trend")
