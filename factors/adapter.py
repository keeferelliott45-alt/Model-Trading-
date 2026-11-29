"""Layer D adapter: portfolio weights -> shared signal schema (pure, no I/O)."""
import pandas as pd

from stack.schema import validate_signals

EPS = 1e-9


def to_signals(weights: pd.DataFrame) -> pd.DataFrame:
    """weights: backtest(...).attrs["weights"]; index = bar open-time t (naive UTC), columns = coins.
    Decision time = t + 1h (bar close), UTC. signal = weight; confidence = |w| / max|w| at that timestamp."""
    w = weights.copy()
    w.index = pd.DatetimeIndex(w.index).tz_localize("UTC") + pd.Timedelta(hours=1)
    w.index.name = "timestamp"
    w.columns.name = "asset"
    long = w.stack().rename("signal").reset_index()
    long = long[long["signal"].abs() > EPS].copy()
    long["asset"] = long["asset"].astype(str)
    long["signal"] = long["signal"].astype(float)
    mx = long.groupby("timestamp")["signal"].transform(lambda s: s.abs().max())
    long["confidence"] = long["signal"].abs() / mx
    return validate_signals(long[["timestamp", "asset", "signal", "confidence"]], "D_factors")
