"""Main dashboard view: KPIs, charts, budget status, AI insights."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from analytics import metrics, anomaly
from services import budget_service, goal_service
from ai import insights as ai_insights


def render(df: pd.DataFrame):
    st.subheader("📊 Dashboard")

    if df.empty:
        st.info("No transactions yet. Add some manually or import a CSV from the "
                 "**Transactions** page to see your dashboard.")
        return

    months_available = sorted(df["date"].dt.strftime("%Y-%m").unique(), reverse=True)
    selected_month = st.selectbox("Month", months_available, index=0)
    start = f"{selected_month}-01"
    end = pd.Period(selected_month, freq="M").end_time.strftime("%Y-%m-%d")

    income = metrics.total_income(df, start, end)
    expenses = metrics.total_expenses(df, start, end)
    save = income - expenses
    rate = metrics.savings_rate(df, start, end)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Income", f"₹{income:,.0f}")
    c2.metric("Total Expenses", f"₹{expenses:,.0f}")
    c3.metric("Savings", f"₹{save:,.0f}")
    c4.metric("Savings Rate", f"{rate}%")

    st.divider()

    col_a, col_b = st.columns([1, 1])

    with col_a:
        st.markdown("**Spending by Category**")
        cat_df = metrics.category_breakdown(df, start, end)
        if cat_df.empty:
            st.caption("No expenses recorded for this month.")
        else:
            fig = px.pie(cat_df, names="category", values="amount", hole=0.45)
            fig.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=350)
            st.plotly_chart(fig, use_container_width=True)

    with col_b:
        st.markdown("**Income vs Expenses (Monthly Trend)**")
        trend = metrics.monthly_trend(df)
        if trend.empty:
            st.caption("Not enough data yet.")
        else:
            fig = go.Figure()
            fig.add_bar(x=trend["month"], y=trend["income"], name="Income")
            fig.add_bar(x=trend["month"], y=trend["expenses"], name="Expenses")
            fig.add_scatter(x=trend["month"], y=trend["savings"], name="Savings",
                             mode="lines+markers", yaxis="y")
            fig.update_layout(barmode="group", margin=dict(t=10, b=10, l=10, r=10), height=350)
            st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Daily Spending**")
    daily = metrics.daily_spending(df, start, end)
    if daily.empty:
        st.caption("No expenses recorded for this month.")
    else:
        fig = px.bar(daily, x="date", y="amount")
        fig.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=280)
        st.plotly_chart(fig, use_container_width=True)

    col_c, col_d = st.columns([1, 1])
    with col_c:
        st.markdown("**Payment Method Usage**")
        pm_df = metrics.payment_method_breakdown(df, start, end)
        if pm_df.empty:
            st.caption("No payment method data available.")
        else:
            fig = px.bar(pm_df, x="payment_method", y="amount")
            fig.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=300)
            st.plotly_chart(fig, use_container_width=True)

    with col_d:
        st.markdown("**Budget Status**")
        status = budget_service.get_budget_status(selected_month, df)
        if status.empty:
            st.caption("No budgets set for this month. Set some on the **Budgets** page.")
        else:
            for _, row in status.iterrows():
                label = f"{row['category']}: ₹{row['spent']:,.0f} / ₹{row['limit_amount']:,.0f}"
                pct = min(row["usage_pct"] / 100, 1.0)
                st.progress(pct, text=label)
                if row["status"] == "exceeded":
                    st.caption(f"⚠️ Budget exceeded ({row['usage_pct']}%)")
                elif row["status"] == "warning":
                    st.caption(f"⚠️ Approaching budget limit ({row['usage_pct']}%)")

    st.divider()
    st.markdown("### 🤖 AI Insights")
    with st.spinner("Analyzing your finances..."):
        summary = ai_insights.build_monthly_summary(df, selected_month)
        result = ai_insights.generate_insights(summary)
    source_label = "AI-generated" if result["source"] == "ai" else "Rule-based (no AI key configured)"
    st.caption(f"Source: {source_label}")
    for line in result["insights"]:
        st.markdown(f"- {line}")

    st.divider()
    st.markdown("### 🎯 Active Goals")
    goals = goal_service.get_goal_progress()
    if goals.empty:
        st.caption("No goals yet. Create one on the **Goals** page.")
    else:
        for _, g in goals.iterrows():
            st.progress(min(g["progress_pct"] / 100, 1.0),
                        text=f"{g['name']}: ₹{g['current_amount']:,.0f} / ₹{g['target_amount']:,.0f} "
                             f"({g['progress_pct']}%)")

    st.divider()
    st.markdown("### ⚠️ Unusual Transactions This Month")
    month_df = df[(df["date"] >= start) & (df["date"] <= end)]
    anomalies = anomaly.detect_anomalies_iqr(month_df)
    if anomalies.empty:
        st.caption("No unusual transactions detected this month.")
    else:
        st.dataframe(
            anomalies[["date", "description", "category", "amount", "category_median"]]
            .rename(columns={"category_median": "typical amount (median)"}),
            use_container_width=True, hide_index=True,
        )
