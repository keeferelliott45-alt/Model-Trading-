"""Layer A adapter: p_t -> shared signal schema (pure, no I/O)."""
import pandas as pd

from stack.schema import validate_signals


def to_signals(p: pd.Series) -> pd.DataFrame:
    """p: risk-on probability indexed by decision date (naive daily, meaning that day's close). signal = p - 0.5, confidence = |p - 0.5| * 2."""
    p = p.dropna().astype(float)
    ts = pd.DatetimeIndex(p.index)
    ts = ts.tz_localize("UTC") if ts.tz is None else ts.tz_convert("UTC")
    df = pd.DataFrame({"timestamp": ts, "asset": "RISK_ON", "signal": (p.to_numpy() - 0.5),
                       "confidence": (p.to_numpy() - 0.5).__abs__() * 2.0})
    return validate_signals(df, "A_regime")
