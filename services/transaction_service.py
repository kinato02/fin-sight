"""
Transaction service: manual entry, CRUD, and CSV import pipeline.

Pipeline: CSV Upload -> Validate columns -> Parse dates -> Normalize amounts
-> Remove/flag duplicates -> Categorize -> Store in SQLite
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

import pandas as pd

from database.db import get_cursor, get_connection

# --- Categorization rules -------------------------------------------------

CATEGORY_RULES: dict[str, list[str]] = {
    "Transportation": ["uber", "ola", "lyft", "taxi", "fuel", "petrol", "diesel",
                        "metro", "bus fare", "parking", "irctc", "railway"],
    "Entertainment": ["netflix", "prime video", "hotstar", "spotify", "movie",
                       "cinema", "pvr", "inox", "youtube premium", "steam", "game"],
    "Bills": ["electricity", "water bill", "gas bill", "broadband", "wifi",
              "mobile recharge", "phone bill", "dth", "insurance premium"],
    "Food": ["swiggy", "zomato", "restaurant", "cafe", "starbucks", "mcdonald",
             "dominos", "pizza", "grocery", "bigbasket", "blinkit", "zepto"],
    "Shopping": ["amazon", "flipkart", "myntra", "ajio", "mall", "shopping"],
    "Healthcare": ["pharmacy", "hospital", "clinic", "doctor", "medicine", "apollo"],
    "Education": ["udemy", "coursera", "tuition", "course", "school fee", "college"],
    "Travel": ["flight", "airbnb", "hotel", "makemytrip", "goibibo", "booking.com"],
    "Subscriptions": ["subscription", "membership", "prime membership"],
    "Rent": ["rent", "landlord"],
}

REQUIRED_CSV_COLUMNS = {"date", "description", "amount"}


def categorize(description: str) -> str:
    """Rule-based keyword categorizer. Falls back to 'Other'."""
    text = (description or "").lower()
    for category, keywords in CATEGORY_RULES.items():
        for kw in keywords:
            if kw in text:
                return category
    return "Other"


# --- Manual entry / CRUD --------------------------------------------------

def add_transaction(
    date: str,
    description: str,
    amount: float,
    type_: str,
    category: Optional[str] = None,
    payment_method: Optional[str] = None,
    merchant: Optional[str] = None,
    notes: Optional[str] = None,
) -> int:
    if type_ not in ("income", "expense"):
        raise ValueError("type_ must be 'income' or 'expense'")
    if amount < 0:
        raise ValueError("amount must be non-negative; sign is derived from type")
    cat = category or (categorize(description) if type_ == "expense" else "Income")
    with get_cursor() as cur:
        cur.execute(
            """INSERT INTO transactions
               (date, description, amount, type, category, payment_method, merchant, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (date, description, amount, type_, cat, payment_method, merchant, notes),
        )
        return cur.lastrowid


def delete_transaction(transaction_id: int) -> None:
    with get_cursor() as cur:
        cur.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))


def update_transaction_category(transaction_id: int, category: str) -> None:
    with get_cursor() as cur:
        cur.execute(
            "UPDATE transactions SET category = ? WHERE id = ?",
            (category, transaction_id),
        )


def get_all_transactions() -> pd.DataFrame:
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            "SELECT * FROM transactions ORDER BY date DESC, id DESC", conn
        )
    finally:
        conn.close()
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


# --- CSV import pipeline ---------------------------------------------------

def _normalize_amount(value) -> float:
    """Handle commas, currency symbols, and negative/positive conventions."""
    if pd.isna(value):
        return 0.0
    s = str(value).strip()
    s = re.sub(r"[₹$,\s]", "", s)
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    try:
        num = float(s)
    except ValueError:
        return 0.0
    if negative:
        num = -num
    return num


def _parse_date(value) -> Optional[str]:
    if pd.isna(value):
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y", "%d %b %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(str(value).strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    try:
        return pd.to_datetime(value, errors="raise").strftime("%Y-%m-%d")
    except Exception:
        return None


def validate_csv_columns(df: pd.DataFrame) -> list[str]:
    """Return a list of missing required columns (case-insensitive check)."""
    lower_cols = {c.lower().strip() for c in df.columns}
    missing = [c for c in REQUIRED_CSV_COLUMNS if c not in lower_cols]
    return missing


def import_csv(file_or_path, max_rows: int = 50_000) -> dict:
    """
    Import transactions from a CSV file (path or file-like object).
    Returns a summary dict with counts of imported/duplicate/invalid rows.
    """
    df = pd.read_csv(file_or_path)
    df.columns = [c.strip().lower() for c in df.columns]

    missing = validate_csv_columns(df)
    if missing:
        raise ValueError(f"CSV is missing required columns: {', '.join(missing)}")

    if len(df) > max_rows:
        raise ValueError(f"CSV has too many rows (limit is {max_rows}).")

    df["date"] = df["date"].apply(_parse_date)
    df["amount"] = df["amount"].apply(_normalize_amount)

    if "type" not in df.columns:
        df["type"] = df["amount"].apply(lambda a: "income" if a > 0 else "expense")
    else:
        df["type"] = df["type"].fillna("").str.lower().replace(
            {"credit": "income", "debit": "expense", "": None}
        )
        df["type"] = df.apply(
            lambda r: r["type"] if r["type"] in ("income", "expense")
            else ("income" if r["amount"] > 0 else "expense"),
            axis=1,
        )

    df["amount"] = df["amount"].abs()

    if "category" not in df.columns:
        df["category"] = None
    df["category"] = df.apply(
        lambda r: r["category"] if pd.notna(r["category"]) and str(r["category"]).strip()
        else (categorize(r.get("description", "")) if r["type"] == "expense" else "Income"),
        axis=1,
    )

    for col in ("payment_method", "merchant", "notes", "description"):
        if col not in df.columns:
            df[col] = None

    total_rows = len(df)
    invalid_mask = df["date"].isna() | df["description"].isna() | (df["amount"] == 0)
    invalid_count = int(invalid_mask.sum())
    df = df[~invalid_mask].copy()

    # Remove obvious duplicates within the file itself
    before = len(df)
    df = df.drop_duplicates(subset=["date", "description", "amount", "type"])
    dup_in_file = before - len(df)

    # Skip rows that already exist in the DB (same date/description/amount/type)
    existing = get_all_transactions()
    dup_in_db = 0
    if not existing.empty:
        existing_keys = set(
            zip(
                existing["date"].dt.strftime("%Y-%m-%d"),
                existing["description"].astype(str),
                existing["amount"].astype(float).round(2),
                existing["type"],
            )
        )
        keep_rows = []
        for _, row in df.iterrows():
            key = (row["date"], str(row["description"]), round(float(row["amount"]), 2), row["type"])
            if key in existing_keys:
                dup_in_db += 1
            else:
                keep_rows.append(row)
        df = pd.DataFrame(keep_rows) if keep_rows else df.iloc[0:0]

    imported = 0
    with get_cursor() as cur:
        for _, row in df.iterrows():
            cur.execute(
                """INSERT INTO transactions
                   (date, description, amount, type, category, payment_method, merchant, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    row["date"], row["description"], float(row["amount"]), row["type"],
                    row["category"], row.get("payment_method"), row.get("merchant"), row.get("notes"),
                ),
            )
            imported += 1

    return {
        "total_rows": total_rows,
        "imported": imported,
        "invalid": invalid_count,
        "duplicates_in_file": dup_in_file,
        "duplicates_in_db": dup_in_db,
    }
