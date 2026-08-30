"""Budgets view: set category budgets and view usage."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from services import budget_service


DEFAULT_CATEGORIES = [
    "Food", "Transportation", "Shopping", "Bills", "Entertainment",
    "Healthcare", "Education", "Travel", "Subscriptions", "Rent", "Other",
]


def render(df: pd.DataFrame):
    st.subheader("📅 Budgets")

    with st.form("set_budget_form"):
        c1, c2, c3 = st.columns(3)
        with c1:
            category = st.selectbox("Category", DEFAULT_CATEGORIES)
        with c2:
            month = st.text_input("Month (YYYY-MM)", value=pd.Timestamp.today().strftime("%Y-%m"))
        with c3:
            limit_amount = st.number_input("Monthly Limit", min_value=0.0, step=100.0)
        submitted = st.form_submit_button("Save Budget", type="primary")
        if submitted:
            try:
                pd.Period(month, freq="M")
            except Exception:
                st.error("Month must be in YYYY-MM format.")
            else:
                budget_service.set_budget(category, month, limit_amount)
                st.success(f"Budget saved: {category} — ₹{limit_amount:,.0f} for {month}.")
                st.rerun()

    st.divider()
    st.markdown("### Current Budgets")
    all_budgets = budget_service.get_budgets()
    if all_budgets.empty:
        st.caption("No budgets set yet.")
        return

    st.dataframe(all_budgets, use_container_width=True, hide_index=True)

    st.markdown("### Usage for a Selected Month")
    months = sorted(all_budgets["month"].unique(), reverse=True)
    selected_month = st.selectbox("Month to review", months)
    status = budget_service.get_budget_status(selected_month, df)
    if status.empty:
        st.caption("No budgets for this month.")
    else:
        for _, row in status.iterrows():
            pct = min(row["usage_pct"] / 100, 1.0)
            st.progress(pct, text=f"{row['category']}: ₹{row['spent']:,.0f} / ₹{row['limit_amount']:,.0f} "
                                   f"({row['usage_pct']}%)")
            if row["status"] == "exceeded":
                st.error(f"{row['category']} budget exceeded by ₹{abs(row['remaining']):,.0f}.")
            elif row["status"] == "warning":
                st.warning(f"{row['category']} is approaching its budget limit.")

    del_id = st.number_input("Budget ID to delete", min_value=0, step=1)
    if st.button("Delete Budget"):
        if del_id > 0:
            budget_service.delete_budget(int(del_id))
            st.success(f"Deleted budget {del_id}.")
            st.rerun()
