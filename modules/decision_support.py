"""Phase 8E: role-oriented decision support grounded in analysis outputs."""
from __future__ import annotations
import pandas as pd


def build_decision_support(
    hotspots: pd.DataFrame | None = None,
    alerts: pd.DataFrame | None = None,
    role: str = "Residents",
) -> pd.DataFrame:
    """Return actions only when supported by supplied hotspot/alert evidence."""
    if role not in {"Residents", "Institutions", "Researchers"}:
        raise ValueError("Unsupported decision-support audience.")
    rows = []
    hot = hotspots.copy() if hotspots is not None else pd.DataFrame()
    active = alerts.copy() if alerts is not None else pd.DataFrame()

    if role == "Residents":
        if not active.empty:
            persistent = active[active.get("pattern", pd.Series(index=active.index, dtype=str)).eq("Persistent elevation")]
            if not persistent.empty:
                for _, r in persistent.iterrows():
                    rows.append({
                        "priority": "Monitor",
                        "location": r.get("location", "Reported station"),
                        "evidence": r.get("reason", "Repeated elevated readings detected."),
                        "recommendation": (
                            "Check current local air-quality guidance and consider reducing prolonged outdoor exertion "
                            "while elevated readings persist. This station signal is not a personal exposure measurement."
                        ),
                    })
        if not rows:
            rows.append({
                "priority": "Routine",
                "location": "Your area",
                "evidence": "No persistent anomaly evidence was supplied to decision support.",
                "recommendation": "Use current local air-quality advisories for day-to-day exposure decisions; do not infer clean air from missing station data.",
            })
    elif role == "Institutions":
        if not hot.empty:
            for _, r in hot.head(10).iterrows():
                trend = str(r.get("trend", "Unknown"))
                rows.append({
                    "priority": "Investigate" if trend == "Increasing" or bool(r.get("relative_hotspot", False)) else "Monitor",
                    "location": r.get("station", "Unknown station"),
                    "evidence": r.get("explanation", "Station comparison available."),
                    "recommendation": (
                        "Increase review frequency, verify instrument/data quality, and compare nearby stations."
                        if trend == "Increasing" or bool(r.get("relative_hotspot", False))
                        else "Continue routine monitoring and reassess when additional observations arrive."
                    ),
                })
        if not rows:
            rows.append({
                "priority": "Data needed",
                "location": "Monitoring network",
                "evidence": "No station-level hotspot analysis was supplied.",
                "recommendation": "Collect comparable measurements with station, pollutant, unit and timestamp metadata before prioritising locations.",
            })
    else:
        if not hot.empty:
            for _, r in hot.head(15).iterrows():
                rows.append({
                    "priority": "Research",
                    "location": r.get("station", "Unknown station"),
                    "evidence": r.get("explanation", "Station comparison available."),
                    "recommendation": "Validate coverage and measurement units, inspect temporal completeness, and test whether the pattern persists across independent observations and nearby stations.",
                })
        if not rows:
            rows.append({
                "priority": "Data quality",
                "location": "Dataset",
                "evidence": "No hotspot results were supplied.",
                "recommendation": "Obtain a sufficiently complete, comparable station dataset before drawing spatial or causal conclusions.",
            })
    return pd.DataFrame(rows)
