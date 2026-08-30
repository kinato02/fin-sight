"""Financial goals view: create goals, contribute, track progress."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from services import goal_service


def render():
    st.subheader("🎯 Financial Goals")

    with st.form("create_goal_form"):
        c1, c2, c3 = st.columns(3)
        with c1:
            name = st.text_input("Goal name (e.g. Laptop Fund)")
        with c2:
            target = st.number_input("Target amount", min_value=0.0, step=1000.0)
        with c3:
            target_date = st.date_input("Target date (optional)", value=None)
        submitted = st.form_submit_button("Create Goal", type="primary")
        if submitted:
            if not name or target <= 0:
                st.error("Please provide a goal name and a target amount greater than 0.")
            else:
                goal_service.create_goal(
                    name=name, target_amount=target,
                    target_date=target_date.strftime("%Y-%m-%d") if target_date else None,
                )
                st.success(f"Goal '{name}' created.")
                st.rerun()

    st.divider()
    goals = goal_service.get_goal_progress()
    if goals.empty:
        st.info("No goals yet — create one above.")
        return

    for _, g in goals.iterrows():
        with st.container(border=True):
            st.markdown(f"**{g['name']}**")
            st.progress(min(g["progress_pct"] / 100, 1.0),
                        text=f"₹{g['current_amount']:,.0f} / ₹{g['target_amount']:,.0f} ({g['progress_pct']}%)")
            cols = st.columns(4)
            cols[0].metric("Remaining", f"₹{g['remaining']:,.0f}")
            cols[1].metric("Target date", g["target_date"] or "—")
            cols[2].metric("Est. completion", g["estimated_completion"] or "—")

            with cols[3]:
                contrib_key = f"contrib_{g['id']}"
                amount = st.number_input("Add contribution", min_value=0.0, step=500.0, key=contrib_key)
                if st.button("Contribute", key=f"btn_{g['id']}"):
                    if amount > 0:
                        goal_service.add_contribution(int(g["id"]), amount, date.today().isoformat())
                        st.success(f"Added ₹{amount:,.0f} to {g['name']}.")
                        st.rerun()

            if st.button("Delete Goal", key=f"del_{g['id']}"):
                goal_service.delete_goal(int(g["id"]))
                st.success(f"Deleted goal '{g['name']}'.")
                st.rerun()
