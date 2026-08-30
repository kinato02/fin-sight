"""
Core financial calculations. Python computes every number here; the AI layer
(ai/insights.py) only explains numbers produced by this module — it never
invents its own figures.
"""
from __future__ import annotations

import pandas as pd


def _filter_period(df: pd.DataFrame, start: str | None, end: str | None) -> pd.DataFrame:
    if df.empty:
        return df
    out = df
    if start:
        out = out[out["date"] >= pd.to_datetime(start)]
    if end:
        out = out[out["date"] <= pd.to_datetime(end)]
    return out


def total_income(df: pd.DataFrame, start: str | None = None, end: str | None = None) -> float:
    d = _filter_period(df, start, end)
    if d.empty:
        return 0.0
    return float(d.loc[d["type"] == "income", "amount"].sum())


def total_expenses(df: pd.DataFrame, start: str | None = None, end: str | None = None) -> float:
    d = _filter_period(df, start, end)
    if d.empty:
        return 0.0
    return float(d.loc[d["type"] == "expense", "amount"].sum())


def savings(df: pd.DataFrame, start: str | None = None, end: str | None = None) -> float:
    return total_income(df, start, end) - total_expenses(df, start, end)


def savings_rate(df: pd.DataFrame, start: str | None = None, end: str | None = None) -> float:
    income = total_income(df, start, end)
    if income <= 0:
        return 0.0
    return round(savings(df, start, end) / income * 100, 1)


def category_breakdown(df: pd.DataFrame, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    d = _filter_period(df, start, end)
    d = d[d["type"] == "expense"] if not d.empty else d
    if d.empty:
        return pd.DataFrame(columns=["category", "amount", "share_pct"])
    grouped = d.groupby("category")["amount"].sum().reset_index()
    grouped = grouped.sort_values("amount", ascending=False)
    total = grouped["amount"].sum()
    grouped["share_pct"] = (grouped["amount"] / total * 100).round(1) if total > 0 else 0.0
    return grouped.reset_index(drop=True)


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Income vs expenses vs savings per month."""
    if df.empty:
        return pd.DataFrame(columns=["month", "income", "expenses", "savings"])
    d = df.copy()
    d["month"] = d["date"].dt.strftime("%Y-%m")
    income = d[d["type"] == "income"].groupby("month")["amount"].sum()
    expenses = d[d["type"] == "expense"].groupby("month")["amount"].sum()
    months = sorted(set(income.index) | set(expenses.index))
    rows = []
    for m in months:
        inc = float(income.get(m, 0.0))
        exp = float(expenses.get(m, 0.0))
        rows.append({"month": m, "income": inc, "expenses": exp, "savings": inc - exp})
    return pd.DataFrame(rows)


def daily_spending(df: pd.DataFrame, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    d = _filter_period(df, start, end)
    d = d[d["type"] == "expense"] if not d.empty else d
    if d.empty:
        return pd.DataFrame(columns=["date", "amount"])
    grouped = d.groupby(d["date"].dt.date)["amount"].sum().reset_index()
    grouped.columns = ["date", "amount"]
    return grouped


def payment_method_breakdown(df: pd.DataFrame, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    d = _filter_period(df, start, end)
    d = d[d["type"] == "expense"] if not d.empty else d
    if d.empty or d["payment_method"].isna().all():
        return pd.DataFrame(columns=["payment_method", "amount"])
    grouped = d.dropna(subset=["payment_method"]).groupby("payment_method")["amount"].sum().reset_index()
    return grouped.sort_values("amount", ascending=False).reset_index(drop=True)


def average_transaction(df: pd.DataFrame, start: str | None = None, end: str | None = None) -> float:
    d = _filter_period(df, start, end)
    d = d[d["type"] == "expense"] if not d.empty else d
    if d.empty:
        return 0.0
    return round(float(d["amount"].mean()), 2)


def month_over_month_change(df: pd.DataFrame, current_month: str, previous_month: str) -> dict:
    """Percentage and absolute change in expenses/income/category spend between two months."""
    d = df.copy()
    if d.empty:
        return {"income_change_pct": 0.0, "expense_change_pct": 0.0, "by_category": pd.DataFrame()}

    d["month"] = d["date"].dt.strftime("%Y-%m")
    cur = d[d["month"] == current_month]
    prev = d[d["month"] == previous_month]

    cur_income = cur.loc[cur["type"] == "income", "amount"].sum()
    prev_income = prev.loc[prev["type"] == "income", "amount"].sum()
    cur_expense = cur.loc[cur["type"] == "expense", "amount"].sum()
    prev_expense = prev.loc[prev["type"] == "expense", "amount"].sum()

    def pct_change(cur_v, prev_v):
        if prev_v == 0:
            return 0.0 if cur_v == 0 else 100.0
        return round((cur_v - prev_v) / prev_v * 100, 1)

    cur_by_cat = cur[cur["type"] == "expense"].groupby("category")["amount"].sum()
    prev_by_cat = prev[prev["type"] == "expense"].groupby("category")["amount"].sum()
    categories = sorted(set(cur_by_cat.index) | set(prev_by_cat.index))
    rows = []
    for c in categories:
        cv, pv = float(cur_by_cat.get(c, 0.0)), float(prev_by_cat.get(c, 0.0))
        rows.append({"category": c, "current": cv, "previous": pv,
                      "change_pct": pct_change(cv, pv), "change_abs": round(cv - pv, 2)})

    return {
        "income_change_pct": pct_change(cur_income, prev_income),
        "expense_change_pct": pct_change(cur_expense, prev_expense),
        "by_category": pd.DataFrame(rows).sort_values("change_abs", ascending=False) if rows else pd.DataFrame(),
    }
