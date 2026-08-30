"""Subscriptions view: detected recurring merchants + estimated cost."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from services import subscription_service


def render(df: pd.DataFrame):
    st.subheader("🔁 Subscriptions")

    if df.empty:
        st.info("No transactions yet.")
        return

    subs = subscription_service.detect_subscriptions(df)
    if subs.empty:
        st.caption("No recurring subscriptions detected yet. A merchant needs to appear with the "
                   "same amount in at least 2 different months to be flagged.")
        return

    total = subscription_service.estimated_monthly_recurring_cost(subs)
    st.metric("Estimated Monthly Recurring Cost", f"₹{total:,.0f}")
    st.dataframe(subs, use_container_width=True, hide_index=True)

    if st.button("Save detected subscriptions"):
        subscription_service.sync_subscriptions_to_db(subs)
        st.success("Saved to subscriptions table.")
