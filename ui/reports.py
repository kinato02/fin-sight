"""Monthly report generation view."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ai import insights as ai_insights


def render(df: pd.DataFrame):
    st.subheader("📄 Monthly Report")

    if df.empty:
        st.info("No transactions yet.")
        return

    months_available = sorted(df["date"].dt.strftime("%Y-%m").unique(), reverse=True)
    month = st.selectbox("Select month", months_available)

    summary = ai_insights.build_monthly_summary(df, month)
    insight_result = ai_insights.generate_insights(summary)

    st.markdown(f"## FinSight Report — {month}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Income", f"₹{summary['total_income']:,.0f}")
    c2.metric("Expenses", f"₹{summary['total_expenses']:,.0f}")
    c3.metric("Savings", f"₹{summary['savings']:,.0f}")
    c4.metric("Savings Rate", f"{summary['savings_rate_pct']}%")

    st.markdown("### Category Breakdown")
    if summary["top_categories"]:
        st.dataframe(pd.DataFrame(summary["top_categories"]), use_container_width=True, hide_index=True)
    else:
        st.caption("No expenses this month.")

    st.markdown("### Budget Performance")
    if summary["budget_warnings"]:
        st.dataframe(pd.DataFrame(summary["budget_warnings"]), use_container_width=True, hide_index=True)
    else:
        st.caption("No budget warnings this month.")

    st.markdown("### Unusual Transactions")
    if summary["unusual_transactions"]:
        st.dataframe(pd.DataFrame(summary["unusual_transactions"]), use_container_width=True, hide_index=True)
    else:
        st.caption("None detected.")

    st.markdown("### Key Observations")
    for line in insight_result["insights"]:
        st.markdown(f"- {line}")

    report_md = _build_markdown_report(summary, insight_result["insights"])
    st.download_button(
        "Download Report (Markdown)", data=report_md,
        file_name=f"finsight_report_{month}.md", mime="text/markdown",
    )


def _build_markdown_report(summary: dict, insight_lines: list[str]) -> str:
    lines = [f"# FinSight Report — {summary['month']}", ""]
    lines.append(f"- Total Income: ₹{summary['total_income']:,.2f}")
    lines.append(f"- Total Expenses: ₹{summary['total_expenses']:,.2f}")
    lines.append(f"- Savings: ₹{summary['savings']:,.2f}")
    lines.append(f"- Savings Rate: {summary['savings_rate_pct']}%")
    lines.append("")
    lines.append("## Category Breakdown")
    for c in summary["top_categories"]:
        lines.append(f"- {c['category']}: ₹{c['amount']:,.2f} ({c['share_pct']}%)")
    lines.append("")
    lines.append("## Budget Warnings")
    if summary["budget_warnings"]:
        for w in summary["budget_warnings"]:
            lines.append(f"- {w['category']}: {w['usage_pct']}% used ({w['status']})")
    else:
        lines.append("- None")
    lines.append("")
    lines.append("## Unusual Transactions")
    if summary["unusual_transactions"]:
        for t in summary["unusual_transactions"]:
            lines.append(f"- {t['date']}: {t['description']} — ₹{t['amount']:,.2f} ({t['category']})")
    else:
        lines.append("- None")
    lines.append("")
    lines.append("## Key Observations")
    for line in insight_lines:
        lines.append(f"- {line}")
    return "\n".join(lines)
