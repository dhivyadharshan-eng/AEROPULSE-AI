# AEROPULSE AI — Phase 9A–9D Performance Improvements

## Goals

Improve the time to open pages, collect real OpenAQ observations, prepare datasets,
run repeated intelligence analyses, and render visual details. The existing SQLite
schema, five primary sidebar sections, six AI Intelligence sections, and separation
of real / historical / simulated data are preserved.

## Implemented

### 9A — Performance audit

Identified the main avoidable delays:
- Live Air Quality automatically called OpenAQ when a browser session first opened.
- OpenAQ location sensor and measurement requests were sequential.
- OpenAQ records were inserted one row at a time with `iterrows()`.
- Multiple AI pages reloaded and re-prepared the same OpenAQ observations.
- The live pollutant trend chart attempted to render every matching raw reading.

### 9B — Collection and database speed

- OpenAQ sensor metadata and per-sensor measurement requests now use a bounded
  thread pool (default 4 workers, configurable through `OPENAQ_MAX_WORKERS`, max 8).
- Each worker has its own HTTP session; sessions are closed after collection.
- Existing retries, request timeouts, data validation, source labels, and API limits remain.
- OpenAQ database writes use vectorized timestamp/value preparation and SQLite
  `executemany()` while retaining `INSERT OR IGNORE` duplicate protection.
- The database schema is unchanged.

### 9C — Analysis and data caching

- Shared OpenAQ reads are cached for 60 seconds.
- Prepared observations and deterministic anomaly / pollution intelligence outputs
  are cached for 5 minutes.
- A successful insert invalidates Streamlit data caches so new measurements appear
  immediately instead of waiting for the TTL.
- A lightweight cache compatibility helper keeps analytical modules importable in
  minimal test environments without Streamlit installed.

### 9D — Page rendering

- Live Air Quality no longer starts a network collection automatically on page entry.
  Existing locally stored observations are shown immediately; collection is explicitly
  started with **Fetch Latest Data**.
- Live pollutant trend visualizations use daily station-and-unit means rather than
  plotting every raw point. Raw records remain stored and downloadable unchanged.

## Configuration

Optional environment variable:

```env
OPENAQ_MAX_WORKERS=4
```

Use a value from 1 to 8. If OpenAQ rate limiting (HTTP 429) occurs, lower this to 2
or 1. The default is intentionally conservative.

## Validation

- Python compilation: passed.
- Automated tests: 18 passed.
- Added regression coverage for bulk insert duplicate safety and the bounded parallel
  collection path.
- No live OpenAQ network benchmark or Render deployment benchmark was run in this
  environment. Actual speedup depends on API latency, rate limits, station count,
  database size, and Render resources.

## Data correctness safeguards

- Only real OpenAQ observations enter the OpenAQ table and the AI analysis workflow.
- Historical uploads and simulated IoT readings remain separate.
- The daily chart is an aggregation for display only; stored raw observations are not
  altered.
- Cache invalidation occurs after successful database inserts.
- No database columns or tables were added or removed.
