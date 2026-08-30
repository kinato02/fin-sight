"""
Insight generation: builds a structured summary of the user's finances, then
either sends it to the configured AI provider for a natural-language
explanation, or generates the explanation with rule-based templates if no
AI provider is configured. Either way, the app remains fully functional.
"""
from __future__ import annotations

import json

import pandas as pd

from analytics import metrics, anomaly
from services import budget_service, subscription_service
from ai.assistant import ask_ai, is_ai_configured, AIUnavailableError
from ai.prompts import INSIGHTS_PROMPT_TEMPLATE, CHAT_PROMPT_TEMPLATE


def build_monthly_summary(df: pd.DataFrame, month: str) -> dict:
    """Structured, fully Python-calculated summary for a given YYYY-MM month."""
    start = f"{month}-01"
    end_ts = pd.Period(month, freq="M").end_time.strftime("%Y-%m-%d")

    prev_period = (pd.Period(month, freq="M") - 1)
    prev_month = str(prev_period)

    income = metrics.total_income(df, start, end_ts)
    expenses = metrics.total_expenses(df, start, end_ts)
    cat_breakdown = metrics.category_breakdown(df, start, end_ts)
    mom = metrics.month_over_month_change(df, month, prev_month)
    budget_status = budget_service.get_budget_status(month, df)
    anomalies = anomaly.detect_anomalies_iqr(df[(df["date"] >= start) & (df["date"] <= end_ts)])

    summary = {
        "month": month,
        "total_income": round(income, 2),
        "total_expenses": round(expenses, 2),
        "savings": round(income - expenses, 2),
        "savings_rate_pct": metrics.savings_rate(df, start, end_ts),
        "top_categories": cat_breakdown.head(5).to_dict(orient="records"),
        "expense_change_vs_prev_month_pct": mom["expense_change_pct"],
        "income_change_vs_prev_month_pct": mom["income_change_pct"],
        "budget_warnings": budget_status[budget_status["status"].isin(["warning", "exceeded"])]
        .to_dict(orient="records"),
        "unusual_transactions": (
            anomalies[["date", "description", "category", "amount", "category_median"]]
            .assign(date=lambda d: d["date"].astype(str))
            .to_dict(orient="records")
            if not anomalies.empty
            else []
        ),
    }
    return summary


def _rule_based_insights(summary: dict) -> list[str]:
    """Deterministic fallback used when no AI provider is configured."""
    lines: list[str] = []

    exp_change = summary["expense_change_vs_prev_month_pct"]
    if exp_change > 0:
        lines.append(f"Spending increased: total expenses are {exp_change}% higher than last month.")
    elif exp_change < 0:
        lines.append(f"Spending decreased: total expenses are {abs(exp_change)}% lower than last month.")

    if summary["top_categories"]:
        top = summary["top_categories"][0]
        lines.append(f"Largest category: {top['category']} represents {top['share_pct']}% of total spending.")

    for w in summary["budget_warnings"]:
        verb = "has exceeded" if w["status"] == "exceeded" else "is approaching"
        lines.append(f"Budget alert: {w['category']} spending {verb} its budget "
                     f"({w['usage_pct']}% used).")

    for t in summary["unusual_transactions"][:2]:
        lines.append(
            f"Unusual transaction: a {t['amount']:.0f} {t['category']} charge on {t['date']} "
            f"is well above the typical amount for that category (median {t['category_median']:.0f})."
        )

    if summary["savings_rate_pct"] >= 20:
        lines.append(f"Healthy savings rate: you saved {summary['savings_rate_pct']}% of income this month.")
    elif summary["total_income"] > 0 and summary["savings_rate_pct"] < 0:
        lines.append("Spending exceeded income this month — expenses were higher than what came in.")

    if not lines:
        lines.append("No significant changes or warnings detected this month based on available data.")

    return lines[:5]


def generate_insights(summary: dict) -> dict:
    """Returns {'insights': [...], 'source': 'ai' | 'rule_based'}."""
    if is_ai_configured():
        try:
            prompt = INSIGHTS_PROMPT_TEMPLATE.format(data_json=json.dumps(summary, default=str))
            text = ask_ai(prompt)
            bullet_lines = [line.strip("-• ").strip() for line in text.split("\n") if line.strip()]
            return {"insights": bullet_lines[:5], "source": "ai"}
        except AIUnavailableError:
            pass
    return {"insights": _rule_based_insights(summary), "source": "rule_based"}


# --- Natural-language chat -------------------------------------------------

def answer_question(question: str, df: pd.DataFrame) -> dict:
    """
    Retrieves relevant pre-calculated data based on the question, then either
    asks the AI to phrase an answer or falls back to a direct templated reply.
    """
    q = question.lower()
    now = pd.Timestamp.today()
    this_month = now.strftime("%Y-%m")
    last_month = str(pd.Period(this_month, freq="M") - 1)

    data: dict = {}

    if "subscription" in q:
        subs = subscription_service.detect_subscriptions(df)
        data = {
            "estimated_monthly_recurring_cost": subscription_service.estimated_monthly_recurring_cost(subs),
            "subscriptions": subs.to_dict(orient="records"),
        }
    elif "biggest" in q or "largest expense" in q:
        expenses = df[df["type"] == "expense"]
        if not expenses.empty:
            top = expenses.loc[expenses["amount"].idxmax()]
            data = {"description": top["description"], "amount": float(top["amount"]),
                    "date": str(top["date"].date()), "category": top["category"]}
        else:
            data = {"message": "No expense transactions recorded yet."}
    elif "different" in q or "compare" in q or "last month" in q:
        mom = metrics.month_over_month_change(df, this_month, last_month)
        data = {
            "income_change_pct": mom["income_change_pct"],
            "expense_change_pct": mom["expense_change_pct"],
            "by_category": mom["by_category"].to_dict(orient="records") if not mom["by_category"].empty else [],
        }
    elif "too much" in q or "over budget" in q or "overspend" in q:
        status = budget_service.get_budget_status(this_month, df)
        data = {"budget_status": status.to_dict(orient="records")}
    elif "food" in q or "category" in q or "spend on" in q:
        cat_breakdown = metrics.category_breakdown(df, f"{this_month}-01")
        data = {"category_breakdown": cat_breakdown.to_dict(orient="records"),
                "month": this_month}
    else:
        data = {
            "total_income_this_month": metrics.total_income(df, f"{this_month}-01"),
            "total_expenses_this_month": metrics.total_expenses(df, f"{this_month}-01"),
            "savings_this_month": metrics.savings(df, f"{this_month}-01"),
        }

    if is_ai_configured():
        try:
            prompt = CHAT_PROMPT_TEMPLATE.format(question=question, data_json=json.dumps(data, default=str))
            text = ask_ai(prompt)
            return {"answer": text, "source": "ai", "data": data}
        except AIUnavailableError:
            pass

    return {"answer": _template_answer(question, data), "source": "rule_based", "data": data}


def _template_answer(question: str, data: dict) -> str:
    """Simple deterministic phrasing used when no AI provider is available."""
    if "message" in data:
        return data["message"]
    if "amount" in data and "description" in data:
        return f"Your biggest expense was '{data['description']}' for {data['amount']:.2f} on {data['date']} ({data['category']})."
    if "estimated_monthly_recurring_cost" in data:
        return f"Estimated recurring monthly cost from detected subscriptions: {data['estimated_monthly_recurring_cost']:.2f}."
    if "category_breakdown" in data:
        rows = data["category_breakdown"]
        if not rows:
            return "No expense data found for this period."
        top = rows[0]
        return f"This month you spent {top['amount']:.2f} on {top['category']} ({top['share_pct']}% of total spending)."
    if "budget_status" in data:
        rows = data["budget_status"]
        over = [r for r in rows if r["status"] in ("warning", "exceeded")]
        if not over:
            return "You're within budget across all tracked categories this month."
        parts = [f"{r['category']} ({r['usage_pct']}% used)" for r in over]
        return "Categories close to or over budget: " + ", ".join(parts) + "."
    if "expense_change_pct" in data:
        return (f"Expenses changed {data['expense_change_pct']}% and income changed "
                f"{data['income_change_pct']}% compared to last month.")
    if "total_expenses_this_month" in data:
        return (f"So far this month: income {data['total_income_this_month']:.2f}, "
                f"expenses {data['total_expenses_this_month']:.2f}, "
                f"savings {data['savings_this_month']:.2f}.")
    return "I couldn't find enough data to answer that yet."
