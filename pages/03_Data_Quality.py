
import streamlit as st

from modules.data_cleaning import (
    clean_openaq_data,
    save_processed_data
)

st.set_page_config(
    page_title="Data Quality | AEROPULSE AI",
    page_icon="🧹",
    layout="wide"
)

st.title("🧹 Data Quality & Preprocessing")

st.caption(
    "Validate and clean real-world OpenAQ measurements."
)

if st.button("Run Data Validation", type="primary"):

    with st.spinner("Validating raw observations..."):

        cleaned, report = clean_openaq_data()

    if cleaned.empty:

        st.warning("No valid OpenAQ observations found.")

    else:

        path = save_processed_data(cleaned)

        st.success("Data validation completed.")

        a, b, c, d = st.columns(4)

        a.metric("Total", report["total"])

        b.metric("Valid", report["valid"])

        c.metric("Invalid", report["invalid"])

        d.metric(
            "Quality",
            f"{report['valid_percentage']}%"
        )

        st.subheader("Validation Report")

        st.json(report)

        st.subheader("Processed Measurements")

        st.dataframe(
            cleaned,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Download Cleaned Dataset",
            cleaned.to_csv(index=False),
            file_name="aeropulse_cleaned.csv",
            mime="text/csv"
        )

        st.caption(f"Saved processed dataset: {path}")
