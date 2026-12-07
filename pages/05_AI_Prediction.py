
import streamlit as st

from modules.data_cleaning import clean_openaq_data

from modules.model_training import train_models

from modules.model_evaluation import compare_models

from modules.model_prediction import predict_next_day

st.set_page_config(
    page_title="AI Prediction",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 AI Air Quality Prediction")

st.caption(
    "Experimental next-day PM2.5 concentration estimation."
)

df, report = clean_openaq_data()

if df.empty:
    st.warning("No validated OpenAQ observations available.")
    st.stop()

if st.button("Train Prediction Models", type="primary"):

    try:

        with st.spinner("Training and evaluating models..."):

            results = train_models(df)

        st.session_state["openaq_model_results"] = results

        st.success("Training completed.")

    except Exception as exc:

        st.error(str(exc))

results = st.session_state.get(
    "openaq_model_results"
)

if results:

    st.subheader("Model Performance")

    metrics = compare_models(results)

    st.dataframe(
        metrics,
        use_container_width=True,
        hide_index=True
    )

    selected_model = st.selectbox(
        "Select trained model",
        list(results.keys())
    )

    if st.button("Generate Next-Day Estimate"):

        from modules.model_training import (
            prepare_daily_data
        )

        from modules.model_prediction import (
            predict_next_day
        )

        model_path = (
            "models/"
            + selected_model.lower().replace(" ", "_")
            + ".joblib"
        )

        try:

            prediction = predict_next_day(
                df,
                model_path
            )

            st.subheader("Prediction Results")

            st.dataframe(
                prediction,
                use_container_width=True,
                hide_index=True
            )

        except Exception as exc:

            st.error(str(exc))

    st.info(
        "Predictions are experimental estimates, not official "
        "CPCB forecasts or AQI classifications."
    )
