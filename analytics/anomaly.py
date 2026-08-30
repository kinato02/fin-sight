"""
Anomaly detection for unusual transactions.

Two statistical approaches are provided:
- IQR method: flags values outside Q1 - 1.5*IQR / Q3 + 1.5*IQR for the category.
- Z-score method: flags values whose standardized score exceeds a threshold.

These are statistical alerts, not proof of fraud, and should be presented to
users as such.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def detect_anomalies_iqr(df: pd.DataFrame, min_samples: int = 4) -> pd.DataFrame:
    """
    Per category, flags expense transactions outside [Q1 - 1.5*IQR, Q3 + 1.5*IQR].
    Categories with fewer than `min_samples` transactions are skipped (not enough
    history to judge what's "normal").
    """
    if df.empty:
        return pd.DataFrame()

    expenses = df[df["type"] == "expense"].copy()
    flagged_frames = []

    for category, group in expenses.groupby("category"):
        if len(group) < min_samples:
            continue
        q1 = group["amount"].quantile(0.25)
        q3 = group["amount"].quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        flagged = group[(group["amount"] < lower) | (group["amount"] > upper)].copy()
        if not flagged.empty:
            flagged["method"] = "IQR"
            flagged["category_median"] = group["amount"].median()
            flagged["threshold_upper"] = upper
            flagged_frames.append(flagged)

    if not flagged_frames:
        return pd.DataFrame()

    result = pd.concat(flagged_frames, ignore_index=True)
    return result.sort_values("amount", ascending=False).reset_index(drop=True)


def detect_anomalies_zscore(df: pd.DataFrame, threshold: float = 2.5, min_samples: int = 4) -> pd.DataFrame:
    """Per category, flags expenses whose z-score exceeds `threshold` in absolute value."""
    if df.empty:
        return pd.DataFrame()

    expenses = df[df["type"] == "expense"].copy()
    flagged_frames = []

    for category, group in expenses.groupby("category"):
        if len(group) < min_samples:
            continue
        mean = group["amount"].mean()
        std = group["amount"].std(ddof=0)
        if std == 0 or np.isnan(std):
            continue
        z = (group["amount"] - mean) / std
        flagged = group[np.abs(z) > threshold].copy()
        if not flagged.empty:
            flagged["method"] = "z-score"
            flagged["z_score"] = z[np.abs(z) > threshold].round(2)
            flagged["category_mean"] = mean
            flagged_frames.append(flagged)

    if not flagged_frames:
        return pd.DataFrame()

    result = pd.concat(flagged_frames, ignore_index=True)
    return result.sort_values("amount", ascending=False).reset_index(drop=True)


def detect_anomalies(df: pd.DataFrame, method: str = "iqr", **kwargs) -> pd.DataFrame:
    if method == "iqr":
        return detect_anomalies_iqr(df, **kwargs)
    elif method == "zscore":
        return detect_anomalies_zscore(df, **kwargs)
    raise ValueError("method must be 'iqr' or 'zscore'")
