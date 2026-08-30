"""Natural-language AI chat over the user's own financial data."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ai import insights as ai_insights
from ai.assistant import is_ai_configured


def render(df: pd.DataFrame):
    st.subheader("💬 Ask FinSight")

    if not is_ai_configured():
        st.caption("No AI provider configured — answers are generated with rule-based templates "
                   "using your real calculated data. Set AI_PROVIDER + an API key in `.env` for "
                   "richer natural-language answers.")

    if df.empty:
        st.info("Add some transactions first so there's data to ask about.")
        return

    example_questions = [
        "How much did I spend on food this month?",
        "What was my biggest expense?",
        "Where am I spending too much?",
        "How much do I spend on subscriptions?",
        "How is this month different from last month?",
    ]
    st.caption("Try: " + " · ".join(f"*{q}*" for q in example_questions))

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    for role, text in st.session_state.chat_history:
        with st.chat_message(role):
            st.markdown(text)

    question = st.chat_input("Ask a question about your finances...")
    if question:
        st.session_state.chat_history.append(("user", question))
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Looking at your data..."):
                result = ai_insights.answer_question(question, df)
            st.markdown(result["answer"])
        st.session_state.chat_history.append(("assistant", result["answer"]))
