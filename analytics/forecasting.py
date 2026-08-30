"""
Future expense estimation.

Starts with a simple moving-average baseline (always available), and adds a
Linear Regression trend estimate once enough monthly history exists. Results
are explicitly presented as estimates, not guarantees.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from analytics.metrics import monthly_trend


def moving_average_forecast(df: pd.DataFrame, window: int = 3) -> dict:
    """Baseline: average of the last `window` months of expenses."""
    trend = monthly_trend(df)
    if trend.empty:
        return {"method": "moving_average", "window": window, "forecast": 0.0, "months_used": 0}
    recent = trend.tail(window)
    forecast = float(recent["expenses"].mean())
    return {
        "method": "moving_average",
        "window": window,
        "forecast": round(forecast, 2),
        "months_used": len(recent),
    }


def linear_regression_forecast(df: pd.DataFrame, min_months: int = 4) -> dict | None:
    """
    Fits a simple linear trend (month index -> total expenses) using scikit-learn.
    Returns None if there isn't enough monthly history yet.
    """
    trend = monthly_trend(df)
    if len(trend) < min_months:
        return None

    from sklearn.linear_model import LinearRegression

    X = np.arange(len(trend)).reshape(-1, 1)
    y = trend["expenses"].values

    model = LinearRegression()
    model.fit(X, y)
    next_index = np.array([[len(trend)]])
    forecast = float(model.predict(next_index)[0])
    forecast = max(0.0, forecast)

    return {
        "method": "linear_regression",
        "forecast": round(forecast, 2),
        "months_used": len(trend),
        "trend_slope_per_month": round(float(model.coef_[0]), 2),
    }


def estimate_next_month_expenses(df: pd.DataFrame) -> dict:
    """
    Combines available methods. Uses linear regression when enough history
    exists (>=4 months), otherwise falls back to the moving-average baseline.
    """
    baseline = moving_average_forecast(df)
    lr = linear_regression_forecast(df)

    if lr is not None:
        primary = lr
        note = "Estimate uses a linear trend fitted on monthly expense history."
    else:
        primary = baseline
        note = "Estimate uses a simple moving average; more monthly history will improve accuracy."

    return {
        "primary_estimate": primary["forecast"],
        "primary_method": primary["method"],
        "baseline_estimate": baseline["forecast"],
        "note": note,
        "details": {"baseline": baseline, "linear_regression": lr},
    }
