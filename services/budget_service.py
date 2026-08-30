"""Budget service: define per-category monthly budgets and track usage."""
from __future__ import annotations

import pandas as pd

from database.db import get_cursor, get_connection


def set_budget(category: str, month: str, limit_amount: float) -> None:
    """month format: YYYY-MM. Upserts if a budget already exists for category+month."""
    with get_cursor() as cur:
        cur.execute(
            """INSERT INTO budgets (category, month, limit_amount)
               VALUES (?, ?, ?)
               ON CONFLICT(category, month) DO UPDATE SET limit_amount = excluded.limit_amount""",
            (category, month, limit_amount),
        )


def delete_budget(budget_id: int) -> None:
    with get_cursor() as cur:
        cur.execute("DELETE FROM budgets WHERE id = ?", (budget_id,))


def get_budgets(month: str | None = None) -> pd.DataFrame:
    conn = get_connection()
    try:
        if month:
            df = pd.read_sql_query(
                "SELECT * FROM budgets WHERE month = ? ORDER BY category", conn, params=(month,)
            )
        else:
            df = pd.read_sql_query("SELECT * FROM budgets ORDER BY month DESC, category", conn)
    finally:
        conn.close()
    return df


def get_budget_status(month: str, transactions_df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns a DataFrame with columns: category, limit_amount, spent, usage_pct, remaining, status
    status is one of: 'ok', 'warning' (>=80%), 'exceeded' (>=100%)
    """
    budgets = get_budgets(month)
    if budgets.empty:
        return pd.DataFrame(
            columns=["category", "limit_amount", "spent", "usage_pct", "remaining", "status"]
        )

    if transactions_df.empty:
        month_expenses = pd.DataFrame(columns=["category", "amount"])
    else:
        df = transactions_df.copy()
        df["month"] = df["date"].dt.strftime("%Y-%m")
        month_expenses = df[(df["month"] == month) & (df["type"] == "expense")]

    spent_by_cat = (
        month_expenses.groupby("category")["amount"].sum()
        if not month_expenses.empty
        else pd.Series(dtype=float)
    )

    rows = []
    for _, b in budgets.iterrows():
        spent = float(spent_by_cat.get(b["category"], 0.0))
        limit_amount = float(b["limit_amount"])
        usage_pct = (spent / limit_amount * 100) if limit_amount > 0 else 0.0
        if usage_pct >= 100:
            status = "exceeded"
        elif usage_pct >= 80:
            status = "warning"
        else:
            status = "ok"
        rows.append(
            {
                "category": b["category"],
                "limit_amount": limit_amount,
                "spent": spent,
                "usage_pct": round(usage_pct, 1),
                "remaining": round(limit_amount - spent, 2),
                "status": status,
            }
        )
    return pd.DataFrame(rows)
