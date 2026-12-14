# AEROPULSE AI — Phase 8B–8F Implementation Notes

## Included phases

- **8A — Pollution Intelligence:** retained from the supplied ZIP.
- **8B — AI Forecasting:** added daily PM2.5 multi-day forecasts (1–14 days), chronological holdout evaluation, MAE/RMSE/R², persistence-baseline comparison, actual-vs-predicted validation data, and empirical 90th-percentile absolute-error ranges.
- **8C — Anomaly Intelligence:** added a prior-observation-only rolling median/MAD detector with an IQR fallback. It distinguishes isolated spikes from repeated elevation.
- **8D — Intelligent Alerts:** added explainable alert generation with location, pollutant, measurement, severity, reason, baseline comparison and recommended verification action.
- **8E — Decision Support:** added evidence-linked actions for Residents, Institutions and Researchers.
- **8F — Integration:** updated the existing AI Intelligence page to contain exactly six internal sections. The primary sidebar remains five sections.

## Data integrity and compatibility

- Existing SQLite database schema and storage modules are unchanged.
- Real OpenAQ, historical-upload and simulated-IoT sources remain separate.
- Forecast values are labelled as estimates, not actual observations.
- Alert and recommendation text does not infer an emissions source or claim an official emergency.
- No new third-party dependencies were added.
- Render start/configuration and existing app entry point are preserved.
- Weather covariates are not used in the new daily forecast because the current OpenAQ workflow does not supply aligned future weather forecasts. The UI states this limitation rather than inventing weather inputs.

## Additional maintenance

- Corrected the virtual sensor generator interval to 15 minutes to match its existing test.
- Moved the manually executable OpenAQ network smoke test from pytest's automatic test-discovery path to `scripts/openaq_connection_check.py`, and corrected its package import. It is still a manual network check, not part of automated tests.

## Validation performed

- Python source compilation: passed.
- Automated test suite: **16 passed**.
- Verified all six internal AI module file mappings exist.
- Verified the main navigation still declares exactly five primary pages.
- Verified `database/schema.sql` is byte-for-byte unchanged from the supplied Phase 8A ZIP.

## Deployment

Install dependencies with `pip install -r requirements.txt`, then run the same Render start command already configured for the project. Before deploying, run `pytest -q` locally and confirm your Render environment variables are still configured. A live Render deployment test has not been performed as part of this ZIP build.
