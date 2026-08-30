"""Transactions view: manual entry, CSV import, browse/search/filter, delete."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from services import transaction_service as txn_service


def render(df: pd.DataFrame):
    st.subheader("💳 Transactions")

    tab1, tab2, tab3 = st.tabs(["Add Manually", "Import CSV", "Browse / Search"])

    with tab1:
        with st.form("add_transaction_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                t_date = st.date_input("Date", value=date.today())
                t_type = st.selectbox("Type", ["expense", "income"])
                t_amount = st.number_input("Amount", min_value=0.0, step=10.0)
            with c2:
                t_desc = st.text_input("Description")
                t_category = st.text_input("Category (leave blank to auto-categorize)")
                t_payment = st.selectbox(
                    "Payment Method", ["UPI", "Credit Card", "Debit Card", "Bank Transfer", "Cash", "Other"]
                )
            t_merchant = st.text_input("Merchant (optional)")
            t_notes = st.text_area("Notes (optional)")
            submitted = st.form_submit_button("Add Transaction", type="primary")

            if submitted:
                if not t_desc or t_amount <= 0:
                    st.error("Please provide a description and an amount greater than 0.")
                else:
                    txn_service.add_transaction(
                        date=t_date.strftime("%Y-%m-%d"),
                        description=t_desc,
                        amount=t_amount,
                        type_=t_type,
                        category=t_category.strip() or None,
                        payment_method=t_payment,
                        merchant=t_merchant or None,
                        notes=t_notes or None,
                    )
                    st.success("Transaction added.")
                    st.rerun()

    with tab2:
        st.markdown("Upload a bank/UPI/expense CSV. Required columns: **date, description, amount** "
                     "(type and category are optional — they'll be inferred).")
        uploaded = st.file_uploader("Choose a CSV file", type=["csv"])
        if uploaded is not None:
            if st.button("Import", type="primary"):
                try:
                    summary = txn_service.import_csv(uploaded)
                    st.success(
                        f"Imported {summary['imported']} of {summary['total_rows']} rows. "
                        f"Skipped {summary['invalid']} invalid, "
                        f"{summary['duplicates_in_file']} duplicate-in-file, "
                        f"{summary['duplicates_in_db']} already-existing rows."
                    )
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

        st.caption("Don't have a file handy? Try the sample at `data/sample_transactions.csv`.")

    with tab3:
        if df.empty:
            st.info("No transactions recorded yet.")
        else:
            c1, c2, c3 = st.columns(3)
            with c1:
                search = st.text_input("Search description/merchant")
            with c2:
                categories = ["All"] + sorted(df["category"].dropna().unique().tolist())
                cat_filter = st.selectbox("Category", categories)
            with c3:
                type_filter = st.selectbox("Type", ["All", "expense", "income"])

            filtered = df.copy()
            if search:
                mask = (
                    filtered["description"].str.contains(search, case=False, na=False)
                    | filtered["merchant"].str.contains(search, case=False, na=False)
                )
                filtered = filtered[mask]
            if cat_filter != "All":
                filtered = filtered[filtered["category"] == cat_filter]
            if type_filter != "All":
                filtered = filtered[filtered["type"] == type_filter]

            st.dataframe(
                filtered[["id", "date", "description", "category", "type", "amount",
                          "payment_method", "merchant"]],
                use_container_width=True, hide_index=True,
            )

            del_id = st.number_input("Transaction ID to delete", min_value=0, step=1)
            if st.button("Delete Transaction"):
                if del_id > 0:
                    txn_service.delete_transaction(int(del_id))
                    st.success(f"Deleted transaction {del_id}.")
                    st.rerun()
