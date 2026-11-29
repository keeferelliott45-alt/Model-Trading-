"""Shared signal schema: timestamp = UTC decision time (bar close, before the 1-bar execution delay).
signal sign = direction, scale defined per layer; confidence in [0, 1].
Every layer adapter returns validate_signals(...) so stack/ and validation/ consume any layer unchanged."""
import numpy as np
import pandas as pd

COLUMNS = ("timestamp", "asset", "signal", "confidence")


class SignalSchemaError(ValueError):
    pass


def validate_signals(df: pd.DataFrame, layer: str) -> pd.DataFrame:
    def bad(msg):
        raise SignalSchemaError(f"[{layer}] {msg}")

    if not isinstance(df, pd.DataFrame):
        bad("input is not a DataFrame")
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        bad(f"missing required column(s): {missing}")
    extra = [c for c in df.columns if c not in COLUMNS and not str(c).startswith("meta_")]
    if extra:
        bad(f"unprefixed extra column(s) (must start with 'meta_'): {extra}")
    if len(df) == 0:
        bad("empty frame")

    ts = df["timestamp"]
    if not isinstance(ts.dtype, pd.DatetimeTZDtype):
        bad(f"timestamp must be tz-aware UTC datetime64, got dtype {ts.dtype}")
    if str(ts.dt.tz) != "UTC":
        bad(f"timestamp must be UTC, got tz {ts.dt.tz}")
    if ts.isna().any():
        bad("timestamp contains NaT")

    asset = df["asset"]
    if not (asset.dtype == object or pd.api.types.is_string_dtype(asset.dtype)):
        bad(f"asset must be str/object, got dtype {asset.dtype}")
    if asset.isna().any() or not asset.map(lambda a: isinstance(a, str) and a.strip() != "").all():
        bad("asset contains empty/NaN/non-string values")

    sig = df["signal"]
    if not pd.api.types.is_numeric_dtype(sig.dtype) or pd.api.types.is_bool_dtype(sig.dtype):
        bad(f"signal must be numeric, got dtype {sig.dtype}")
    if not np.isfinite(sig.astype(float)).all():
        bad("signal contains NaN or +/-inf")

    conf = df["confidence"]
    if not pd.api.types.is_numeric_dtype(conf.dtype) or pd.api.types.is_bool_dtype(conf.dtype):
        bad(f"confidence must be numeric, got dtype {conf.dtype}")
    c = conf.astype(float)
    if c.isna().any():
        bad("confidence contains NaN")
    if ((c < 0) | (c > 1)).any():
        bad("confidence outside [0, 1]")

    if df.duplicated(subset=["timestamp", "asset"]).any():
        bad("duplicate (timestamp, asset) pairs")

    meta = [c_ for c_ in df.columns if c_ not in COLUMNS]
    return df[list(COLUMNS) + meta].reset_index(drop=True)
