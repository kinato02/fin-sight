import pandas as pd
import pytest

from analytics import anomaly


@pytest.fixture
def food_spending_df():
    rows = []
    normal_amounts = [200, 250, 300, 220, 280, 260, 240, 310]
    for i, amt in enumerate(normal_amounts):
        rows.append({"date": f"2026-06-{i+1:02d}", "type": "expense", "category": "Food", "amount": amt})
    # one clear outlier
    rows.append({"date": "2026-06-20", "type": "expense", "category": "Food", "amount": 4500})
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    return df


def test_iqr_detects_outlier(food_spending_df):
    result = anomaly.detect_anomalies_iqr(food_spending_df)
    assert not result.empty
    assert 4500 in result["amount"].values


def test_iqr_skips_small_categories():
    rows = [
        {"date": "2026-06-01", "type": "expense", "category": "Travel", "amount": 100},
        {"date": "2026-06-02", "type": "expense", "category": "Travel", "amount": 9000},
    ]
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    # only 2 samples, below default min_samples=4, so nothing should be flagged
    result = anomaly.detect_anomalies_iqr(df)
    assert result.empty


def test_zscore_detects_outlier(food_spending_df):
    result = anomaly.detect_anomalies_zscore(food_spending_df, threshold=2.0)
    assert not result.empty
    assert 4500 in result["amount"].values


def test_detect_anomalies_dispatch(food_spending_df):
    result_iqr = anomaly.detect_anomalies(food_spending_df, method="iqr")
    result_z = anomaly.detect_anomalies(food_spending_df, method="zscore")
    assert not result_iqr.empty
    assert not result_z.empty
    with pytest.raises(ValueError):
        anomaly.detect_anomalies(food_spending_df, method="invalid")


def test_empty_dataframe_returns_empty():
    empty = pd.DataFrame(columns=["date", "type", "category", "amount"])
    assert anomaly.detect_anomalies_iqr(empty).empty
    assert anomaly.detect_anomalies_zscore(empty).empty
