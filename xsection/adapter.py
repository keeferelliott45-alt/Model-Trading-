"""Layer C adapter: cross-sectional predictions -> shared signal schema (pure, no I/O)."""
import pandas as pd

from stack.schema import validate_signals


def to_signals(preds: pd.DataFrame) -> pd.DataFrame:
    """preds: columns date (bar open-time, naive UTC), coin, pred (from xsection/hourly.py::walk).
    Decision time = date + 1h, UTC. signal = cross-sectional z-score of pred; confidence = |rank_pct - 0.5| * 2.
    Timestamps with < 3 coins or zero std are dropped."""
    d = preds[["date", "coin", "pred"]].dropna(subset=["pred"]).copy()
    d["timestamp"] = pd.DatetimeIndex(d["date"]).tz_localize("UTC") + pd.Timedelta(hours=1)
    g = d.groupby("timestamp")["pred"]
    d["n"] = g.transform("size")
    d["std"] = g.transform(lambda s: s.std(ddof=1))
    d = d[(d["n"] >= 3) & (d["std"] > 0)].copy()
    g = d.groupby("timestamp")["pred"]
    d["signal"] = (d["pred"] - g.transform("mean")) / d["std"]
    d["confidence"] = ((g.rank(pct=True) - 0.5).abs() * 2).clip(0, 1)
    d["asset"] = d["coin"].astype(str)
    return validate_signals(d[["timestamp", "asset", "signal", "confidence"]], "C_xsection")
