
import plotly.express as px


def pollutant_time_chart(
    df,
    parameter,
    title=None
):

    data = df[
        df["pollutant"] == parameter
    ].copy()

    if data.empty:
        return None

    fig = px.scatter(
        data,
        x="timestamp",
        y="value",
        color="station",
        title=title or f"{parameter.upper()} Monitoring",
        labels={
            "timestamp": "Observation time (UTC)",
            "value": "Measured concentration",
            "station": "Monitoring station"
        }
    )

    fig.update_layout(
        template="plotly_white",
        hovermode="x unified",
        title_x=0.02
    )

    return fig


def station_comparison_chart(df, parameter):

    data = df[
        df["pollutant"] == parameter
    ]

    if data.empty:
        return None

    summary = (
        data.groupby("station")["value"]
        .mean()
        .reset_index()
        .sort_values("value")
    )

    fig = px.bar(
        summary,
        x="value",
        y="station",
        orientation="h",
        title=f"Average {parameter.upper()} by Station",
        labels={
            "value": "Average measured value",
            "station": "Station"
        }
    )

    fig.update_layout(
        template="plotly_white"
    )

    return fig
