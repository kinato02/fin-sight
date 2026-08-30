"""Future expense estimation view."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics import forecasting, metrics


def render(df: pd.DataFrame):
    st.subheader("🔮 Future Expense Estimation")

    if df.empty:
        st.info("No transactions yet.")
        return

    result = forecasting.estimate_next_month_expenses(df)
    st.metric("Estimated Next Month's Expenses", f"₹{result['primary_estimate']:,.0f}",
               help=result["note"])
    st.caption(f"Method used: **{result['primary_method']}**. {result['note']}")

    trend = metrics.monthly_trend(df)
    if not trend.empty:
        fig = go.Figure()
        fig.add_bar(x=trend["month"], y=trend["expenses"], name="Actual Expenses")
        fig.add_scatter(
            x=[f"Next ({(pd.Period(trend['month'].iloc[-1]) + 1)})"],
            y=[result["primary_estimate"]],
            mode="markers", marker=dict(size=14, symbol="star"), name="Forecast",
        )
        fig.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=350)
        st.plotly_chart(fig, use_container_width=True)

    st.warning("This is a statistical estimate based on your own spending history, not a guarantee "
               "of future expenses.")

    with st.expander("Details"):
        st.json(result["details"])
