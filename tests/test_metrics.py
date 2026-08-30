import pandas as pd
import pytest

from analytics import metrics


@pytest.fixture
def sample_df():
    data = [
        {"date": "2026-06-01", "type": "income", "amount": 65000, "category": "Income", "payment_method": "Bank Transfer"},
        {"date": "2026-06-05", "type": "expense", "amount": 3000, "category": "Food", "payment_method": "UPI"},
        {"date": "2026-06-10", "type": "expense", "amount": 2000, "category": "Transportation", "payment_method": "UPI"},
        {"date": "2026-06-15", "type": "expense", "amount": 5000, "category": "Food", "payment_method": "Credit Card"},
        {"date": "2026-07-01", "type": "income", "amount": 65000, "category": "Income", "payment_method": "Bank Transfer"},
        {"date": "2026-07-05", "type": "expense", "amount": 6000, "category": "Food", "payment_method": "UPI"},
    ]
    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["date"])
    return df


def test_total_income(sample_df):
    assert metrics.total_income(sample_df, "2026-06-01", "2026-06-30") == 65000


def test_total_expenses(sample_df):
    assert metrics.total_expenses(sample_df, "2026-06-01", "2026-06-30") == 10000


def test_savings_and_rate(sample_df):
    assert metrics.savings(sample_df, "2026-06-01", "2026-06-30") == 55000
    assert metrics.savings_rate(sample_df, "2026-06-01", "2026-06-30") == pytest.approx(84.6, abs=0.1)


def test_category_breakdown(sample_df):
    result = metrics.category_breakdown(sample_df, "2026-06-01", "2026-06-30")
    food_row = result[result["category"] == "Food"].iloc[0]
    assert food_row["amount"] == 8000


def test_monthly_trend(sample_df):
    trend = metrics.monthly_trend(sample_df)
    assert list(trend["month"]) == ["2026-06", "2026-07"]
    assert trend.loc[trend["month"] == "2026-06", "expenses"].iloc[0] == 10000


def test_month_over_month_change(sample_df):
    result = metrics.month_over_month_change(sample_df, "2026-07", "2026-06")
    # expenses went from 10000 -> 6000, a 40% decrease
    assert result["expense_change_pct"] == pytest.approx(-40.0, abs=0.1)


def test_empty_dataframe():
    empty = pd.DataFrame(columns=["date", "type", "amount", "category", "payment_method"])
    empty["date"] = pd.to_datetime(empty["date"])
    assert metrics.total_income(empty) == 0.0
    assert metrics.total_expenses(empty) == 0.0
    assert metrics.savings_rate(empty) == 0.0
    assert metrics.category_breakdown(empty).empty
