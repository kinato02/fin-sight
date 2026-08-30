"""
Subscription tracker: detects recurring merchants/amounts from transaction
history and estimates monthly recurring cost.
"""
from __future__ import annotations

import pandas as pd

from database.db import get_cursor, get_connection


def detect_subscriptions(transactions_df: pd.DataFrame, min_occurrences: int = 2) -> pd.DataFrame:
    """
    Groups expense transactions by (merchant-or-description, rounded amount) and
    flags groups that repeat across at least `min_occurrences` distinct months
    as likely subscriptions.
    """
    if transactions_df.empty:
        return pd.DataFrame(
            columns=["merchant", "amount", "frequency", "occurrences", "last_seen", "next_expected"]
        )

    df = transactions_df[transactions_df["type"] == "expense"].copy()
    if df.empty:
        return pd.DataFrame(
            columns=["merchant", "amount", "frequency", "occurrences", "last_seen", "next_expected"]
        )

    df["merchant_key"] = df["merchant"].fillna(df["description"]).str.lower().str.strip()
    df["amount_bucket"] = df["amount"].round(0)
    df["month"] = df["date"].dt.to_period("M")

    grouped = df.groupby(["merchant_key", "amount_bucket"])
    rows = []
    for (merchant_key, amount_bucket), g in grouped:
        distinct_months = g["month"].nunique()
        if distinct_months >= min_occurrences:
            last_seen = g["date"].max()
            display_name = g.sort_values("date").iloc[-1]["merchant"] or g.sort_values("date").iloc[-1]["description"]
            rows.append(
                {
                    "merchant": display_name,
                    "amount": float(amount_bucket),
                    "frequency": "monthly",
                    "occurrences": int(distinct_months),
                    "last_seen": last_seen.strftime("%Y-%m-%d"),
                    "next_expected": (last_seen + pd.DateOffset(months=1)).strftime("%Y-%m-%d"),
                }
            )
    result = pd.DataFrame(rows).sort_values("amount", ascending=False) if rows else pd.DataFrame(
        columns=["merchant", "amount", "frequency", "occurrences", "last_seen", "next_expected"]
    )
    return result.reset_index(drop=True)


def estimated_monthly_recurring_cost(subscriptions_df: pd.DataFrame) -> float:
    if subscriptions_df.empty:
        return 0.0
    return float(subscriptions_df["amount"].sum())


def sync_subscriptions_to_db(subscriptions_df: pd.DataFrame) -> None:
    """Persist detected subscriptions into the subscriptions table (upsert-like)."""
    with get_cursor() as cur:
        for _, row in subscriptions_df.iterrows():
            cur.execute(
                """INSERT INTO subscriptions (merchant, amount, frequency, last_seen, next_expected)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(merchant, amount) DO UPDATE SET
                       last_seen = excluded.last_seen,
                       next_expected = excluded.next_expected""",
                (row["merchant"], row["amount"], row["frequency"], row["last_seen"], row["next_expected"]),
            )


def get_saved_subscriptions() -> pd.DataFrame:
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT * FROM subscriptions ORDER BY amount DESC", conn)
    finally:
        conn.close()
    return df
