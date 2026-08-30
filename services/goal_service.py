"""Financial goals service: create goals, record contributions, track progress."""
from __future__ import annotations

from datetime import date, datetime

import pandas as pd

from database.db import get_cursor, get_connection


def create_goal(name: str, target_amount: float, current_amount: float = 0.0,
                 target_date: str | None = None) -> int:
    with get_cursor() as cur:
        cur.execute(
            """INSERT INTO goals (name, target_amount, current_amount, target_date)
               VALUES (?, ?, ?, ?)""",
            (name, target_amount, current_amount, target_date),
        )
        return cur.lastrowid


def add_contribution(goal_id: int, amount: float, contribution_date: str | None = None,
                      note: str | None = None) -> None:
    contribution_date = contribution_date or date.today().isoformat()
    with get_cursor() as cur:
        cur.execute(
            "INSERT INTO goal_contributions (goal_id, amount, date, note) VALUES (?, ?, ?, ?)",
            (goal_id, amount, contribution_date, note),
        )
        cur.execute(
            "UPDATE goals SET current_amount = current_amount + ? WHERE id = ?",
            (amount, goal_id),
        )


def delete_goal(goal_id: int) -> None:
    with get_cursor() as cur:
        cur.execute("DELETE FROM goals WHERE id = ?", (goal_id,))


def get_goals() -> pd.DataFrame:
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT * FROM goals ORDER BY created_at DESC", conn)
    finally:
        conn.close()
    return df


def get_goal_progress() -> pd.DataFrame:
    """
    Adds progress_pct, remaining, and an estimated completion date based on
    the average monthly contribution rate for each goal.
    """
    goals = get_goals()
    if goals.empty:
        return goals

    conn = get_connection()
    try:
        contributions = pd.read_sql_query("SELECT * FROM goal_contributions", conn)
    finally:
        conn.close()

    rows = []
    for _, g in goals.iterrows():
        target = float(g["target_amount"])
        current = float(g["current_amount"])
        progress_pct = round((current / target * 100), 1) if target > 0 else 0.0
        remaining = round(target - current, 2)

        est_completion = None
        gid = g["id"]
        contribs = contributions[contributions["goal_id"] == gid] if not contributions.empty else pd.DataFrame()
        if not contribs.empty and remaining > 0:
            contribs = contribs.copy()
            contribs["date"] = pd.to_datetime(contribs["date"])
            months_span = max(
                1,
                (contribs["date"].max().to_period("M") - contribs["date"].min().to_period("M")).n + 1,
            )
            avg_monthly = contribs["amount"].sum() / months_span
            if avg_monthly > 0:
                months_needed = remaining / avg_monthly
                est_completion = (
                    pd.Timestamp.today() + pd.DateOffset(months=round(months_needed))
                ).strftime("%Y-%m")

        rows.append(
            {
                "id": gid,
                "name": g["name"],
                "target_amount": target,
                "current_amount": current,
                "target_date": g["target_date"],
                "progress_pct": progress_pct,
                "remaining": remaining,
                "estimated_completion": est_completion,
            }
        )
    return pd.DataFrame(rows)
