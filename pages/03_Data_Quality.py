
import streamlit as st
from modules.table_style import display_dataframe
import pandas as pd

from modules.data_cleaning import clean_openaq_data


st.set_page_config(
    page_title="Data Quality | AeroPulse AI",
    page_icon="🔍",
    layout="wide",
)

st.title("🔍 Data Quality & Validation")

st.caption(
    "Quality assessment of real-world OpenAQ observations."
)

st.info(
    "This page processes only real OpenAQ API observations. "
    "Historical uploads, virtual IoT readings and AI predictions "
    "are kept separate."
)

if st.button("Run Data Quality Analysis", type="primary"):

    with st.spinner("Validating and processing OpenAQ observations..."):

        try:
            cleaned, report = clean_openaq_data()

            st.session_state["quality_data"] = cleaned
            st.session_state["quality_report"] = report

            st.success("Data quality analysis completed.")

        except Exception as error:
            st.error(f"Data processing failed: {error}")


if "quality_report" not in st.session_state:

    st.warning(
        "Click 'Run Data Quality Analysis' to inspect the data."
    )

else:

    cleaned = st.session_state["quality_data"]
    report = st.session_state["quality_report"]

    total = report.get("total", 0)
    valid = report.get("valid", 0)
    invalid = report.get("invalid", 0)
    percentage = report.get("valid_percentage", 0)

    st.subheader("Overall Data Quality")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total observations", f"{total:,}")
    col2.metric("Valid observations", f"{valid:,}")
    col3.metric("Invalid observations", f"{invalid:,}")
    col4.metric("Valid data", f"{percentage:.2f}%")

    st.progress(
        min(max(float(percentage) / 100, 0.0), 1.0)
    )

    st.divider()

    st.subheader("Validation Issue Breakdown")

    issues = report.get("issues", {})

    if issues:

        issue_df = pd.DataFrame(
            [
                {
                    "Validation issue": name.replace("_", " ").title(),
                    "Affected records": count,
                }
                for name, count in issues.items()
            ]
        )

        issue_df = issue_df.sort_values(
            "Affected records",
            ascending=False,
        )

        display_dataframe(
            issue_df,
            use_container_width=True,
            hide_index=True,
        )

        st.caption(
            "Issue counts can overlap: one observation may have "
            "more than one validation problem."
        )

    else:
        st.info("No validation issues were reported.")

    st.divider()

    st.subheader("Cleaning Results")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Processed observations",
        f"{report.get('cleaned_records', 0):,}",
    )

    col2.metric(
        "Excluded observations",
        f"{report.get('removed_records', 0):,}",
    )

    col3.metric(
        "Potential outliers",
        f"{report.get('potential_outliers', 0):,}",
    )

    st.caption(
        "Potential outliers are flagged for investigation. "
        "They are not automatically removed."
    )

    st.divider()

    if not cleaned.empty:

        st.subheader("Potential Outlier Records")

        outliers = cleaned[
            cleaned["is_potential_outlier"]
        ]

        if outliers.empty:
            st.success("No potential outliers detected.")

        else:
            display_dataframe(
                outliers,
                use_container_width=True,
                hide_index=True,
            )

        st.divider()

        st.subheader("Processed OpenAQ Observations")

        st.write(
            f"Showing {len(cleaned):,} processed observations."
        )

        display_dataframe(
            cleaned,
            use_container_width=True,
            hide_index=True,
        )

        csv_data = cleaned.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            label="Download Processed Data (CSV)",
            data=csv_data,
            file_name="aeropulse_openaq_cleaned.csv",
            mime="text/csv",
        )

    else:
        st.warning("No valid OpenAQ observations are available.")

    with st.expander("Processing Notes"):

        for note in report.get("processing_notes", []):
            st.write(f"• {note}")
