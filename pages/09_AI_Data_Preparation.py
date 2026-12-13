
"""AEROPULSE AI — Phase 4A OpenAQ data readiness dashboard."""

import pandas as pd
import plotly.express as px
import streamlit as st

from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
from modules.openaq_preparation import prepare_phase4a


st.set_page_config(
    page_title="AI Data Preparation | AEROPULSE AI",
    page_icon="🧠",
    layout="wide",
)

st.title("🧠 AI Dataset Preparation")
st.caption(
    "Phase 4A — Inspect and prepare real OpenAQ observations "
    "before machine-learning development."
)

st.info(
    "This dashboard reads only the real OpenAQ database. "
    "Historical CSV uploads, Virtual IoT readings, and AI predictions "
    "are excluded. The original database records are never modified."
)

if st.button("Refresh OpenAQ Dataset Analysis", type="primary"):
    st.cache_data.clear()
    st.rerun()

try:
    with st.spinner("Inspecting real OpenAQ observations..."):
        result = prepare_phase4a()
except Exception as error:
    st.error(f"Dataset preparation failed: {error}")
    st.stop()

raw = result["raw"]
report = result["report"]
prepared = result["prepared"]
daily = result["daily"]

if raw.empty:
    st.warning(
        "No real OpenAQ observations are available in the database. "
        "Collect observations from the Real Air Quality page first."
    )
    st.stop()

st.subheader("1. Dataset Overview")

a, b, c, d = st.columns(4)
a.metric("Raw OpenAQ records", f"{report['total_records']:,}")
b.metric("Pollutants", report["pollutants"])
c.metric("Monitoring sensors", f"{report['sensors']:,}")
d.metric("Monitoring stations", f"{report['stations']:,}")

if report["date_min"] is not None:
    st.caption(
        "Available observation period (UTC): "
        f"{report['date_min']:%Y-%m-%d %H:%M} to "
        f"{report['date_max']:%Y-%m-%d %H:%M}"
    )

st.divider()
st.subheader("2. Data Quality Inspection")

q1, q2, q3, q4, q5 = st.columns(5)
q1.metric("Duplicate records", f"{report['duplicate_records']:,}")
q2.metric("Invalid timestamps", f"{report['invalid_timestamps']:,}")
q3.metric("Invalid values", f"{report['invalid_values']:,}")
q4.metric("Negative values", f"{report['negative_values']:,}")
q5.metric("Future timestamps", f"{report['future_timestamps']:,}")

st.caption(
    "These are diagnostic counts. Negative readings and future timestamps "
    "are flagged for review and excluded from the prepared copy; raw records "
    "remain unchanged."
)

st.markdown("**Missing values by column**")
if not report["missing"].empty:
    display_dataframe(
        report["missing"],
        use_container_width=True,
        hide_index=True,
    )

st.divider()
st.subheader("3. Pollutant Coverage")

pollutant_summary = report["pollutant_summary"].copy()

if not pollutant_summary.empty:
    display_dataframe(
        pollutant_summary,
        use_container_width=True,
        hide_index=True,
    )

    chart = px.bar(
        pollutant_summary.head(15),
        x="pollutant",
        y="observations",
        color="observations",
        title="OpenAQ Observation Count by Pollutant",
        labels={
            "pollutant": "Pollutant",
            "observations": "Number of observations",
        },
        color_continuous_scale="Blues",
    )
    chart.update_layout(
        xaxis_title="Pollutant",
        yaxis_title="Observation count",
        showlegend=False,
    )
    render_plotly_chart(chart, use_container_width=True)

st.divider()
st.subheader("4. Prepared Dataset")

p1, p2, p3 = st.columns(3)
p1.metric("Usable observation rows", f"{len(prepared):,}")
p2.metric("Daily sensor series rows", f"{len(daily):,}")

candidate_count = (
    int(
        daily.loc[
            daily["forecast_screening_candidate"],
            ["sensor_id", "pollutant", "unit"],
        ].drop_duplicates().shape[0]
    )
    if not daily.empty
    else 0
)
p3.metric("Preliminary forecast candidates", candidate_count)

st.caption(
    "Prepared rows are a separate in-memory copy. Duplicate keys, invalid "
    "timestamps, non-numeric or negative values, missing sensor identifiers, "
    "and future timestamps are excluded from this copy."
)

if prepared.empty:
    st.warning("No usable OpenAQ rows remain after preparation.")
else:
    st.markdown("**Prepared observation sample**")
    display_dataframe(
        prepared.head(100),
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        "Download Prepared OpenAQ Observations",
        prepared.to_csv(index=False).encode("utf-8"),
        file_name="aeropulse_prepared_openaq_observations.csv",
        mime="text/csv",
    )

st.divider()
st.subheader("5. Daily Forecasting Readiness")

if daily.empty:
    st.warning("A daily dataset could not be created from the available data.")
else:
    series_summary = (
        daily.groupby(
            ["sensor_id", "pollutant", "unit"],
            dropna=False,
        )
        .agg(
            first_day=("date", "min"),
            last_day=("date", "max"),
            days_present=("days_present", "max"),
            calendar_days=("calendar_days", "max"),
            coverage_percent=("coverage_percent", "max"),
            observations=("observations", "sum"),
            forecast_screening_candidate=(
                "forecast_screening_candidate", "max"
            ),
        )
        .reset_index()
        .sort_values(
            ["forecast_screening_candidate", "days_present"],
            ascending=[False, False],
        )
    )

    st.markdown("**Sensor and pollutant series summary**")
    display_dataframe(
        series_summary,
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        "Download Daily OpenAQ Dataset",
        daily.to_csv(index=False).encode("utf-8"),
        file_name="aeropulse_openaq_daily_dataset.csv",
        mime="text/csv",
    )

    st.markdown("**Daily average concentration preview**")
    selected_pollutant = st.selectbox(
        "Choose pollutant to inspect",
        sorted(daily["pollutant"].dropna().unique().tolist()),
    )

    pollutant_daily = daily[
        daily["pollutant"] == selected_pollutant
    ].copy()

    sensor_options = sorted(
        pollutant_daily["sensor_id"].dropna().unique().tolist()
    )

    if sensor_options:
        selected_sensor = st.selectbox(
            "Choose sensor",
            sensor_options,
            format_func=lambda value: str(value),
        )

        sensor_daily = pollutant_daily[
            pollutant_daily["sensor_id"] == selected_sensor
        ].sort_values("date")

        unit = sensor_daily["unit"].iloc[0]

        figure = px.line(
            sensor_daily,
            x="date",
            y="daily_mean",
            markers=True,
            title=(
                f"Daily Average {selected_pollutant.upper()} "
                f"— Sensor {selected_sensor}"
            ),
            labels={
                "date": "Date (UTC)",
                "daily_mean": f"Daily mean concentration ({unit})",
            },
            hover_data=["observations", "daily_min", "daily_max"],
        )
        figure.update_layout(
            xaxis_title="Date (UTC)",
            yaxis_title=f"Daily mean concentration ({unit})",
        )
        render_plotly_chart(figure, use_container_width=True)

st.divider()
st.subheader("6. Phase 4A Interpretation")

st.markdown(
    """
    - **Raw records:** Original observations stored in the OpenAQ table.
    - **Prepared observations:** A cleaned copy for downstream analysis.
    - **Daily dataset:** Daily mean, minimum, maximum, and observation count
      for each sensor, pollutant, and unit.
    - **Forecast candidate:** A preliminary screening label for series with
      at least 60 observed days and at least 50% calendar-day coverage.
    """
)

st.warning(
    "A candidate label does not mean that a series is ready for reliable "
    "prediction. We must still inspect measurement frequency, gaps, unit "
    "consistency, station history, and forecast horizon before training."
)

st.success(
    "Phase 4A inspection completed. No raw OpenAQ records were changed."
)
