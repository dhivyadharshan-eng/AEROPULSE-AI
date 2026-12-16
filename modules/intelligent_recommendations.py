
"""AEROPULSE AI — Phase 10E Intelligent Action Recommendations."""

from __future__ import annotations

from typing import Any

import pandas as pd


PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}

RECOMMENDATION_COLUMNS = [
    "priority",
    "category",
    "station",
    "recommended_action",
    "reason",
    "supporting_evidence",
    "source_phase",
]


def _get_frame(source: Any, *keys: str) -> pd.DataFrame:
    """Accept either a DataFrame or a result dictionary containing one."""
    if isinstance(source, pd.DataFrame):
        return source.copy()

    if isinstance(source, dict):
        for key in keys:
            value = source.get(key)
            if isinstance(value, pd.DataFrame):
                return value.copy()

    return pd.DataFrame()


def _number(row: pd.Series, *columns: str) -> float | None:
    for column in columns:
        if column in row.index:
            value = pd.to_numeric(row[column], errors="coerce")
            if pd.notna(value):
                return float(value)
    return None


def _text(row: pd.Series, *columns: str, default: str = "") -> str:
    for column in columns:
        if column in row.index and pd.notna(row[column]):
            value = str(row[column]).strip()
            if value and value.lower() not in {"nan", "none"}:
                return value
    return default


def _add(
    items: list[dict[str, str]],
    *,
    priority: str,
    category: str,
    station: str,
    action: str,
    reason: str,
    evidence: str,
    source: str,
) -> None:
    items.append(
        {
            "priority": priority,
            "category": category,
            "station": station or "Multiple stations",
            "recommended_action": action,
            "reason": reason,
            "supporting_evidence": evidence,
            "source_phase": source,
        }
    )


def build_intelligent_recommendations(
    *,
    spatial: Any = None,
    patterns: Any = None,
    forecasts: Any = None,
    impact: Any = None,
    max_recommendations: int = 50,
) -> dict[str, Any]:
    """Build deterministic, evidence-linked recommendations.

    Inputs may be DataFrames or result dictionaries:
      spatial: result containing a 'stations' DataFrame
      patterns: result containing a 'stations' DataFrame
      forecasts: result containing a 'forecasts' DataFrame
      impact: result containing a 'stations' DataFrame

    The function does not modify source data or perform external actions.
    """

    if (
        isinstance(max_recommendations, bool)
        or int(max_recommendations) != max_recommendations
        or max_recommendations < 1
    ):
        raise ValueError("max_recommendations must be a positive integer.")

    spatial_df = _get_frame(spatial, "stations")
    pattern_df = _get_frame(patterns, "stations")
    forecast_df = _get_frame(forecasts, "forecasts", "insights")
    impact_df = _get_frame(impact, "stations")

    items: list[dict[str, str]] = []

    # ---------------------------------------------------------
    # Phase 10A — Spatial hotspot recommendations
    # ---------------------------------------------------------
    if not spatial_df.empty:
        for _, row in spatial_df.iterrows():
            status = _text(row, "spatial_status", "status").lower()
            station = _text(row, "station", "station_name")
            peer_count = _number(row, "nearby_station_count")
            difference = _number(
                row,
                "difference_from_peer_percent",
                "difference_percent",
            )

            if "higher than nearby peers" in status or (
                difference is not None and difference >= 20
            ):
                priority = "High" if difference is not None and difference >= 40 else "Medium"
                evidence_parts = []

                if difference is not None:
                    evidence_parts.append(
                        f"{difference:.1f}% above the nearby-peer mean"
                    )
                if peer_count is not None:
                    evidence_parts.append(
                        f"{int(peer_count)} nearby comparison stations"
                    )

                _add(
                    items,
                    priority=priority,
                    category="Spatial hotspot",
                    station=station,
                    action=(
                        "Prioritize a review of this station and compare its "
                        "recent readings with nearby stations using the same "
                        "pollutant and measurement unit."
                    ),
                    reason=(
                        "The station is elevated relative to its nearby "
                        "comparison group. This is a screening signal, not "
                        "proof of an emission source."
                    ),
                    evidence="; ".join(evidence_parts) or status,
                    source="Phase 10A — Spatial Intelligence",
                )

    # ---------------------------------------------------------
    # Phase 10B — Recurring pollution patterns
    # ---------------------------------------------------------
    if not pattern_df.empty:
        for _, row in pattern_df.iterrows():
            station = _text(row, "station", "station_name")
            trend = _text(row, "trend").lower()
            recurring_hour = _text(
                row,
                "recurring_peak_hour_utc",
                default="",
            )
            peak_share = _number(row, "recurring_peak_share_percent")
            variability = _number(row, "variability_cv_percent")
            observations = _number(row, "observations")

            increasing = (
                "increasing" in trend
                and "not" not in trend
                and "no " not in trend
            )
            recurring = (
                recurring_hour
                and recurring_hour.lower() not in {"nan", "none", "unavailable"}
            )

            if increasing or recurring:
                priority = (
                    "High"
                    if increasing and recurring and peak_share is not None
                    and peak_share >= 50
                    else "Medium"
                )

                evidence_parts = []
                if increasing:
                    evidence_parts.append(f"daily trend: {trend}")
                if recurring:
                    evidence_parts.append(
                        f"recurring peak hour: {recurring_hour} UTC"
                    )
                if peak_share is not None:
                    evidence_parts.append(
                        f"peak-hour share: {peak_share:.1f}%"
                    )
                if variability is not None:
                    evidence_parts.append(
                        f"variability: {variability:.1f}%"
                    )
                if observations is not None:
                    evidence_parts.append(
                        f"{int(observations)} observations"
                    )

                _add(
                    items,
                    priority=priority,
                    category="Recurring pollution pattern",
                    station=station,
                    action=(
                        "Schedule closer monitoring during the identified "
                        "period and compare the pattern across additional "
                        "days before deciding on a response."
                    ),
                    reason=(
                        "The station shows a recurring peak period or an "
                        "increasing descriptive daily trend."
                    ),
                    evidence="; ".join(evidence_parts),
                    source="Phase 10B — Pollution Pattern Analysis",
                )

    # ---------------------------------------------------------
    # Phase 10C — Forecast-based preparedness
    # ---------------------------------------------------------
    if not forecast_df.empty:
        # One recommendation per sensor/forecast result, not one per day.
        row = forecast_df.iloc[0]
        station = _text(
            row,
            "station",
            "sensor_id",
            default="Selected forecast sensor",
        )
        direction = _text(
            row,
            "forecast_vs_recent_baseline",
            "forecast_direction",
            default="",
        )
        reliability = _text(
            row,
            "historical_reliability",
            default="Not assessed",
        )
        change = _number(
            row,
            "recent_change_percent",
            "recent_change",
        )
        predicted = _number(row, "predicted_value")
        unit = _text(row, "unit")

        direction_lower = direction.lower()
        forecast_increasing = any(
            phrase in direction_lower
            for phrase in (
                "higher",
                "above",
                "increasing",
                "rising",
            )
        )

        if forecast_increasing:
            priority = (
                "Medium"
                if "low" in reliability.lower()
                or "limited" in reliability.lower()
                or "unavailable" in reliability.lower()
                else "High"
            )

            evidence_parts = [f"forecast direction: {direction}"]
            evidence_parts.append(
                f"historical reliability: {reliability}"
            )
            if change is not None:
                evidence_parts.append(
                    f"recent observed change: {change:.1f}%"
                )
            if predicted is not None:
                evidence_parts.append(
                    f"forecast estimate: {predicted:.2f} {unit}".strip()
                )

            _add(
                items,
                priority=priority,
                category="Forecast preparedness",
                station=station,
                action=(
                    "Review the upcoming forecast period, check the latest "
                    "observations, and prepare additional monitoring if the "
                    "increase is confirmed by new measurements."
                ),
                reason=(
                    "The forecast is above the recent observed baseline. "
                    "Forecast estimates remain experimental and should be "
                    "checked against subsequent observations."
                ),
                evidence="; ".join(evidence_parts),
                source="Phase 10C — Advanced Forecast Insights",
            )

    # ---------------------------------------------------------
    # Phase 10D — Recorded environmental-impact screening
    # ---------------------------------------------------------
    if not impact_df.empty:
        for _, row in impact_df.iterrows():
            station = _text(row, "station", "station_name")
            status = _text(
                row,
                "screening_status",
                "impact_status",
                "status",
            )
            status_lower = status.lower()
            exceedance = _number(
                row,
                "exceedance_percent",
                "percentage_above_threshold",
                "exceedance_percentage",
            )
            count = _number(
                row,
                "observation_count",
                "observations",
                "count",
            )
            threshold = _number(row, "threshold")
            mean_value = _number(row, "mean_value", "mean")
            unit = _text(row, "unit")

            frequent = (
                "frequent recorded exceedances" in status_lower
                or (exceedance is not None and exceedance >= 25)
            )
            occasional = (
                "occasional recorded exceedances" in status_lower
                or (
                    exceedance is not None
                    and 0 < exceedance < 25
                )
            )
            insufficient = "insufficient" in status_lower

            if frequent or occasional:
                priority = "High" if frequent else "Medium"
                evidence_parts = []

                if exceedance is not None:
                    evidence_parts.append(
                        f"{exceedance:.1f}% of recorded observations "
                        "were above the selected threshold"
                    )
                if count is not None:
                    evidence_parts.append(
                        f"{int(count)} observations assessed"
                    )
                if threshold is not None:
                    evidence_parts.append(
                        f"screening threshold: {threshold:g} {unit}".strip()
                    )
                if mean_value is not None:
                    evidence_parts.append(
                        f"station mean: {mean_value:.2f} {unit}".strip()
                    )

                _add(
                    items,
                    priority=priority,
                    category="Recorded threshold exceedances",
                    station=station,
                    action=(
                        "Review the station's exceedance dates, verify "
                        "measurement consistency, and compare with nearby "
                        "stations before prioritizing a field investigation."
                    ),
                    reason=(
                        "A proportion of recorded observations exceeded the "
                        "selected screening threshold. This does not establish "
                        "continuous exposure or a regulatory violation."
                    ),
                    evidence="; ".join(evidence_parts) or status,
                    source="Phase 10D — Environmental Impact Assessment",
                )

            elif insufficient:
                _add(
                    items,
                    priority="Low",
                    category="Data coverage",
                    station=station,
                    action=(
                        "Collect or review additional valid observations "
                        "before drawing conclusions about this station."
                    ),
                    reason=(
                        "The available observation count is insufficient "
                        "for a reliable station-level screening summary."
                    ),
                    evidence=status,
                    source="Phase 10D — Environmental Impact Assessment",
                )

    # ---------------------------------------------------------
    # Cross-cutting data sufficiency recommendation
    # ---------------------------------------------------------
    if not any((spatial_df.size, pattern_df.size, forecast_df.size, impact_df.size)):
        _add(
            items,
            priority="Low",
            category="Data availability",
            station="All selected analyses",
            action=(
                "Generate or refresh the Phase 10A–10D analyses using "
                "available real OpenAQ observations."
            ),
            reason=(
                "No usable upstream analysis results were supplied to "
                "the recommendation engine."
            ),
            evidence="Spatial, pattern, forecast, and impact inputs were empty.",
            source="Phase 10E — Data availability check",
        )

    recommendations = pd.DataFrame(
        items,
        columns=RECOMMENDATION_COLUMNS,
    )

    if not recommendations.empty:
        recommendations["_priority_order"] = (
            recommendations["priority"].map(PRIORITY_ORDER).fillna(9)
        )
        recommendations = (
            recommendations.sort_values(
                ["_priority_order", "category", "station"],
                kind="stable",
            )
            .drop(columns="_priority_order")
            .head(int(max_recommendations))
            .reset_index(drop=True)
        )

    counts = (
        recommendations["priority"].value_counts().to_dict()
        if not recommendations.empty
        else {}
    )

    return {
        "recommendations": recommendations,
        "total": len(recommendations),
        "high": int(counts.get("High", 0)),
        "medium": int(counts.get("Medium", 0)),
        "low": int(counts.get("Low", 0)),
        "message": (
            f"Generated {len(recommendations)} evidence-linked "
            "recommendation(s)."
            if not recommendations.empty
            else "No action recommendations were triggered by the supplied results."
        ),
    }
