"""
Centralized, deterministic JSON normalization and strict serialization utilities.
"""
from __future__ import annotations

import json
import math
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
import pandas as pd


def normalize_for_json(value: Any) -> Any:
    """
    Recursively converts pandas, NumPy, datetime, Decimal, and missing values
    into strict JSON-compatible Python primitives without stringifying unsupported types.
    """
    if value is None or value is pd.NA or value is pd.NaT:
        return None

    # Booleans must be checked before ints (bool is a subclass of int in Python)
    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    if isinstance(value, (int, np.integer)):
        return int(value)

    if isinstance(value, (float, np.floating)):
        f_val = float(value)
        if math.isnan(f_val) or math.isinf(f_val):
            return None
        return f_val

    if isinstance(value, Decimal):
        if value.is_nan() or value.is_infinite():
            return None
        return float(value)

    if isinstance(value, pd.Timestamp):
        if pd.isna(value):
            return None
        return value.isoformat()

    if isinstance(value, pd.Timedelta):
        if pd.isna(value):
            return None
        return value.isoformat()

    if isinstance(value, (datetime, date, time)):
        return value.isoformat()

    if isinstance(value, timedelta):
        return pd.Timedelta(value).isoformat()

    if isinstance(value, str):
        return value

    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", errors="replace")

    if isinstance(value, dict):
        normalized_dict = {}
        for k, v in value.items():
            if isinstance(k, (str, int, float, bool)) and not (isinstance(k, float) and (math.isnan(k) or math.isinf(k))):
                key = str(k) if not isinstance(k, str) else k
            elif isinstance(k, (pd.Timestamp, datetime, date)):
                key = k.isoformat()
            else:
                raise TypeError(f"Unsupported dict key type for strict JSON serialization: {type(k).__name__}")
            normalized_dict[key] = normalize_for_json(v)
        return normalized_dict

    if isinstance(value, (list, tuple)):
        return [normalize_for_json(item) for item in value]

    if isinstance(value, (np.ndarray, pd.Series, pd.Index)):
        return [normalize_for_json(item) for item in value.tolist()]

    # Handle pandas.NA / pandas.NaT / scalar missing values safely
    if value is pd.NA or value is pd.NaT:
        return None
    try:
        na_check = pd.isna(value)
        if isinstance(na_check, (bool, np.bool_)) and bool(na_check):
            return None
    except Exception:
        pass

    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def strict_json_dumps(value: Any) -> str:
    """Normalizes and serializes a value with allow_nan=False."""
    normalized = normalize_for_json(value)
    return json.dumps(normalized, allow_nan=False)
