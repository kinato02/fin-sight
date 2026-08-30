"""
FinSight — Smart Expense & Financial Analyzer
Main Streamlit entry point.

Run with:  streamlit run app.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

# Make sure the project root is importable regardless of the working directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

load_dotenv()

from database.db import init_db
from services import transaction_service

st.set_page_config(page_title="FinSight", page_icon="💰", layout="wide")

init_db()


def load_transactions():
    return transaction_service.get_all_transactions()


def load_sample_data():
    sample_path = Path(__file__).resolve().parent / "data" / "sample_transactions.csv"
    summary = transaction_service.import_csv(str(sample_path))
    return summary


def main():
    st.sidebar.title("💰 FinSight")
    st.sidebar.caption("Understand your money. Control your spending. Reach your goals.")

    df = load_transactions()

    if df.empty:
        st.sidebar.info("No data yet.")
        if st.sidebar.button("Load sample data"):
            summary = load_sample_data()
            st.sidebar.success(f"Loaded {summary['imported']} sample transactions.")
            st.rerun()

    page = st.sidebar.radio(
        "Navigate",
        ["Dashboard", "Transactions", "Budgets", "Goals", "Subscriptions",
         "Forecast", "AI Chat", "Reports"],
    )

    from ai.assistant import is_ai_configured
    ai_status = "🟢 AI provider configured" if is_ai_configured() else "⚪ Rule-based mode (no AI key set)"
    st.sidebar.divider()
    st.sidebar.caption(ai_status)

    df = load_transactions()  # reload in case sample data was just added

    if page == "Dashboard":
        from ui import dashboard
        dashboard.render(df)
    elif page == "Transactions":
        from ui import transactions
        transactions.render(df)
    elif page == "Budgets":
        from ui import budgets
        budgets.render(df)
    elif page == "Goals":
        from ui import goals
        goals.render()
    elif page == "Subscriptions":
        from ui import subscriptions
        subscriptions.render(df)
    elif page == "Forecast":
        from ui import forecast
        forecast.render(df)
    elif page == "AI Chat":
        from ui import chat
        chat.render(df)
    elif page == "Reports":
        from ui import reports
        reports.render(df)


if __name__ == "__main__":
    main()
