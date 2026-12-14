# AEROPULSE AI

**Intelligent Air Pollution Monitoring, PM2.5 Hotspot Identification and Prediction System**  
*Intelligent insights for cleaner air.*

A local, software-only environmental analytics application combining user-provided historical air-quality observations, a labelled virtual sensor network, station-level hotspot ranking, trend analysis, and time-aware machine-learning estimates. No physical sensors or external IoT service are required.

## Data integrity

- **Historical** records come only from a CSV supplied by the user. The application preserves a source label and does not bundle fabricated historical records.
- **Simulated IoT** readings are generated locally with station baselines, commute-hour patterns, seasonal variation, sensor noise, and occasional spikes. They are stored separately and never train historical prediction models.
- **Predictions** are model estimates from historical station records. They are not official forecasts or AQI predictions.
- The default PM2.5 threshold of 60 µg/m³ is a configurable educational 24-hour concentration threshold, not an official AQI classification. Confirm an appropriate source and threshold for formal use.

No performance score is bundled. Metrics are computed on a chronological holdout from uploaded observations.

## System architecture

~~~mermaid
flowchart LR
  CSV[Historical CSV] --> MAP[Column mapping and validation] --> CLEAN[Cleaning and provenance] --> HDB[(SQLite historical tables)]
  SIM[Virtual sensor generator] --> CHECK[Validation and simulated label] --> SDB[(SQLite simulated table)]
  HDB --> UI[Streamlit analytics]
  SDB --> UI
  HDB --> FE[Daily past-only lag features] --> ML[Chronological model comparison] --> PRED[Next-day estimate and metrics]
  HDB --> HOT[Station ranking and trends]
  UI --> EXP[CSV report export]
~~~

### Data flow

1. Map CSV fields to timestamp, station and PM2.5; PM10, coordinates, temperature and humidity are optional.
2. Parse timestamps, coerce numeric measurements, null impossible negative pollutant and out-of-range coordinate values, remove rows missing required values, and remove duplicate station/time/PM2.5 observations.
3. Store historical measurements in historical_readings. Virtual sensor values go to simulated_readings.
4. Explore station statistics and trends. Map points appear only when valid source coordinates exist.
5. The model aggregates daily means and builds lag and rolling features from past days before holding out the latest chronological portion for evaluation.

### Database ER diagram

~~~mermaid
erDiagram
  MONITORING_STATIONS ||--o{ HISTORICAL_READINGS : records
  MONITORING_STATIONS ||--o{ PREDICTIONS : receives
  MONITORING_STATIONS ||--o{ ALERTS : raises
  MONITORING_STATIONS { string station_id PK string station_name float latitude float longitude string data_source }
  HISTORICAL_READINGS { int reading_id PK string station_id FK datetime timestamp float pm25 float pm10 float temperature float humidity string source }
  SIMULATED_READINGS { int reading_id PK string station_id datetime timestamp float pm25 float pm10 float temperature float humidity string device_status }
  PREDICTIONS { int prediction_id PK string station_id FK datetime prediction_timestamp date target_date float predicted_pm25 int predicted_class string model_name }
  ALERTS { int alert_id PK string station_id FK string alert_type string severity float value float threshold datetime timestamp string source }
~~~

### ML and virtual IoT workflows

~~~mermaid
flowchart LR
  HIST[Historical readings] --> DAILY[Daily PM2.5 mean] --> LAGS[Previous 1, 2, 3 days; shifted 7-day mean; calendar] --> SPLIT[Chronological holdout]
  SPLIT --> REG[Linear and Random Forest regression] --> SCORES[MAE, RMSE, R²]
  SPLIT --> CLS[Balanced Logistic classification when both classes exist] --> CM[Accuracy, precision, recall, F1, confusion matrix]
~~~

~~~mermaid
flowchart LR
  GEN[Virtual sensor generator] --> CHECK[Range checks and simulated label] --> STORE[(SQLite simulated_readings)] --> VIEW[Sensor status and recent readings]
~~~

## Modules

- app.py: Streamlit navigation and workflows.
- modules/data_ingestion.py: flexible CSV mapping, validation and cleaning.
- modules/iot_simulator.py: seeded virtual sensor patterns.
- modules/prediction.py: daily feature engineering, chronological evaluation, regression and classification.
- modules/hotspot_detection.py and trend_analysis.py: station rankings and trends.
- modules/alert_system.py and report_generator.py: threshold alerts and CSV exports.
- database/db.py and schema.sql: SQLite repository and schema.
- tests/: focused coverage for cleaning, simulation, analytics, forecasting and persistence.

## Install and run on Windows

Install Python 3.10+ and Git. From this folder:

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
~~~

Open the local URL printed by Streamlit. SQLite is created at data/aeropulse.sqlite3. Set AEROPULSE_DB to choose another path. Do not commit databases or uploaded datasets.

Run tests with:

~~~powershell
pytest -q
~~~

## Use

1. In **Historical Data**, upload a CSV, map columns, validate and import.
2. Use **Trend Analysis**, **Pollution Hotspots** and **AI Predictions** with imported observations.
3. Use **Simulated IoT Monitoring** to generate a reproducible virtual sensor batch. The source is labelled and isolated.
4. Use **Alerts** for threshold indicators and **Reports** for separate historical or simulated CSV exports.

The ML workflow requires at least 12 daily supervised rows after lag construction. Sparse or gapped histories may be insufficient. Holdout metrics can vary substantially and should not be interpreted as generalizable model performance.

## Dataset and limitations

No sample historical dataset is included. Upload data whose reuse terms permit it, and verify station/time/unit metadata before analysis. Possible sources include [OpenAQ](https://openaq.org/) and the [CPCB Central Control Room](https://app.cpcbccr.com/ccr/); this application does not fetch these sources automatically. Coverage, station consistency, units, missingness and timestamp alignment affect all results.

Hotspots are station-level statistical rankings by mean PM2.5 and frequency at or above a configured threshold. Sparse station networks do not support precise regional claims. Maps need supplied coordinates.

Implemented: CSV ingestion and cleaning, SQLite persistence, separate simulated data, station rankings, daily/monthly trends, coordinate map, next-day regression model comparison, high-day logistic classification when training contains both classes, threshold alerts and CSV exports.

Limitations: simulation is generated on demand rather than running as a background daemon; Start/Pause/Stop are session controls. There is no external API ingestion, PDF export, saved model lifecycle or model explanation chart. Optional weather columns are preserved but not used by ML. Predictions use pollutant history and calendar features. These features are not claimed as implemented.

## Tests

Tests cover normalization and duplicate removal, simulator reproducibility and labelling, hotspot/trend calculations, leakage-safe target construction and model metrics, and SQLite round-trip persistence.
"# AEROPULSE-AI" 


## Theme-aware charts and tables

All page-level Plotly charts and Streamlit data tables use the shared rendering helpers:

- `modules/visualization.py` — `render_plotly_chart()`
- `modules/table_style.py` — `display_dataframe()`

Both helpers read the `aeropulse_theme` session-state value set by `modules/ui_theme.py`. When adding a new page, import the relevant helper and use it instead of calling `st.plotly_chart()` or `st.dataframe()` directly. The Glassmorphism setting remains a separate global UI option.

## Navigation and maintenance

The main navigation is configured in `app.py`. The AI Intelligence page embeds the existing AI feature pages; keep their filenames stable unless you also update the mapping in `pages/04_AI_Intelligence.py`.

The theme update does not change OpenAQ collection, SQLite schema/storage, data preparation, prediction, or anomaly-detection algorithms.


## Phase 8 — AI Intelligence

All AI capabilities are embedded inside the existing **AI Intelligence** page.
The primary sidebar remains exactly five sections: Overview, Live Air Quality,
Analytics, AI Intelligence and Reports.

### Internal AI Intelligence sections

1. AI Intelligence Overview
2. AI Forecasting
3. Pollution Intelligence (Phase 8A)
4. Anomaly Intelligence (Phase 8C)
5. Intelligent Alerts (Phase 8D)
6. Decision Support (Phase 8E)

### Phase 8B forecasting

The daily PM2.5 forecaster evaluates a chronological holdout, compares model
error with a persistence baseline, and recursively estimates up to 14 future
days. The displayed range uses the 90th percentile of absolute chronological
holdout errors. It is an empirical error range, not a probabilistic guarantee.
Forecasting requires sufficient daily history and does not interpolate missing
days. Weather inputs are not currently used because aligned future weather
forecasts are not available in this workflow.

### Phase 8C anomaly intelligence

Anomaly analysis compares each observation only with earlier observations
from the same sensor, pollutant and unit. A robust median/MAD baseline with an
IQR fallback is used. The workflow distinguishes isolated spikes from repeated
elevation and does not treat a single unusual observation as an emergency.

### Phase 8D intelligent alerts

Alerts include location, pollutant, measured value, severity, explanation,
baseline comparison and a recommended verification/monitoring action. This
Phase 8 alert view is generated from available OpenAQ observations and does
not change the existing persistent alert database schema.

### Phase 8E decision support

Recommendations are generated for residents, institutions and researchers
from supplied hotspot and anomaly evidence. The engine does not infer emission
sources, causal explanations or regulatory violations. When evidence is
missing, it explicitly recommends collecting or validating data.

### Phase 8F integration

The AI Intelligence page provides six internal sections without adding primary
sidebar entries. The original database schema and storage modules are retained.
Historical uploads, real OpenAQ observations and simulated IoT readings remain
separate. Forecasts are labelled as estimates and never represented as actual
measurements.

Run the full test suite with `pytest -q`. The Phase 8 implementation ZIP was validated with 16 passing tests.


## Phase 9 — Performance and Production Readiness

See `PHASE9_IMPLEMENTATION_NOTES.md` for the performance audit, bounded parallel OpenAQ collection, batch database inserts, shared caching, and lighter chart rendering. Configure `OPENAQ_MAX_WORKERS` from 1 to 8 (default 4); reduce it if OpenAQ rate limits are encountered.

## Phase 9F — Render deployment and final verification

A Render Blueprint is provided in `render.yaml`. It configures a single-instance
Streamlit service, the `/_stcore/health` health check, bounded OpenAQ request settings,
and a persistent disk for the SQLite database. See
[`docs/RENDER_DEPLOYMENT.md`](docs/RENDER_DEPLOYMENT.md) before applying it to an
existing service. In particular, back up existing SQLite data before changing disk
mounts or `AEROPULSE_DB`. SQLite on a Render persistent disk is a single-instance
setup; do not scale this service horizontally while it uses SQLite.
