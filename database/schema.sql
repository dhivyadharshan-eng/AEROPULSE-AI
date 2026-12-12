
-- ==========================================
-- AEROPULSE AI - DATABASE SCHEMA
-- ==========================================

-- 1. Monitoring Stations
CREATE TABLE IF NOT EXISTS monitoring_stations (
    station_id TEXT PRIMARY KEY,
    station_name TEXT NOT NULL,
    city TEXT,
    latitude REAL,
    longitude REAL,
    data_source TEXT NOT NULL
);

-- 2. CSV Upload Batches
CREATE TABLE IF NOT EXISTS upload_batches (
    upload_id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    record_count INTEGER NOT NULL DEFAULT 0
);

-- 3. Historical Readings
CREATE TABLE IF NOT EXISTS historical_readings (
    reading_id INTEGER PRIMARY KEY,
    station_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    pm25 REAL,
    pm10 REAL,
    temperature REAL,
    humidity REAL,
    source TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    upload_id TEXT,
    UNIQUE(station_id, timestamp, source),
    FOREIGN KEY(station_id)
        REFERENCES monitoring_stations(station_id)
);

-- 4. Simulated Readings
CREATE TABLE IF NOT EXISTS simulated_readings (
    reading_id INTEGER PRIMARY KEY,
    station_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    pm25 REAL NOT NULL,
    pm10 REAL NOT NULL,
    temperature REAL NOT NULL,
    humidity REAL NOT NULL,
    device_status TEXT NOT NULL,
    latitude REAL,
    longitude REAL
);

-- 5. Predictions
CREATE TABLE IF NOT EXISTS predictions (
    prediction_id INTEGER PRIMARY KEY,
    station_id TEXT NOT NULL,
    prediction_timestamp TEXT NOT NULL,
    target_date TEXT NOT NULL,
    predicted_pm25 REAL NOT NULL,
    predicted_class INTEGER,
    model_name TEXT NOT NULL
);

-- 6. Alerts
CREATE TABLE IF NOT EXISTS alerts (
    alert_id INTEGER PRIMARY KEY,
    station_id TEXT NOT NULL,
    alert_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    value REAL NOT NULL,
    threshold REAL NOT NULL,
    timestamp TEXT NOT NULL,
    source TEXT NOT NULL
);

-- ==========================================
-- HISTORICAL AND SIMULATED DATA INDEXES
-- ==========================================

CREATE INDEX IF NOT EXISTS idx_hist_time
ON historical_readings(timestamp);

CREATE INDEX IF NOT EXISTS idx_hist_station_time
ON historical_readings(station_id, timestamp);

CREATE INDEX IF NOT EXISTS idx_sim_time
ON simulated_readings(timestamp);

-- ==========================================
-- 7. OPENAQ API V3 OBSERVATIONS
-- ==========================================

CREATE TABLE IF NOT EXISTS openaq_readings (
    reading_id INTEGER PRIMARY KEY,

    location_id INTEGER NOT NULL,
    sensor_id INTEGER NOT NULL,

    station TEXT NOT NULL,
    city TEXT,

    pollutant TEXT NOT NULL,
    timestamp TEXT NOT NULL,

    value REAL NOT NULL,
    unit TEXT,

    latitude REAL,
    longitude REAL,

    source TEXT NOT NULL DEFAULT 'OpenAQ API v3',
    fetched_at TEXT NOT NULL,

    -- Prevent duplicate observations
    UNIQUE(sensor_id, timestamp, pollutant)
);

-- ==========================================
-- OPENAQ PERFORMANCE INDEXES
-- ==========================================

CREATE INDEX IF NOT EXISTS idx_openaq_station_time
ON openaq_readings(station, timestamp);

CREATE INDEX IF NOT EXISTS idx_openaq_pollutant_time
ON openaq_readings(pollutant, timestamp);

-- ==========================================
-- 8. OPENAQ COLLECTION LOGS
-- ==========================================

CREATE TABLE IF NOT EXISTS openaq_collection_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    status TEXT NOT NULL,
    locations_found INTEGER DEFAULT 0,
    sensors_processed INTEGER DEFAULT 0,
    measurements_received INTEGER DEFAULT 0,
    records_inserted INTEGER DEFAULT 0,
    error_message TEXT
);

-- ==========================================
-- 9. OPENAQ SENSOR CHECKPOINTS
-- ==========================================

CREATE TABLE IF NOT EXISTS openaq_checkpoints (
    sensor_id INTEGER PRIMARY KEY,
    last_successful_timestamp TEXT,
    updated_at TEXT NOT NULL
);

-- ==========================================
-- 10. OPENAQ ANOMALY ALERTS
-- ==========================================

CREATE TABLE IF NOT EXISTS openaq_anomaly_alerts (
    alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT NOT NULL UNIQUE,
    sensor_id INTEGER NOT NULL,
    station TEXT,
    pollutant TEXT NOT NULL,
    measurement REAL NOT NULL,
    unit TEXT,
    severity TEXT NOT NULL,
    anomaly_type TEXT,
    robust_z_score REAL,
    observation_timestamp TEXT NOT NULL,
    detected_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Open',
    updated_at TEXT NOT NULL
);

-- ==========================================
-- 11. ANOMALY ALERT INDEXES
-- ==========================================

CREATE INDEX IF NOT EXISTS idx_openaq_alert_status
ON openaq_anomaly_alerts(status);

CREATE INDEX IF NOT EXISTS idx_openaq_alert_timestamp
ON openaq_anomaly_alerts(observation_timestamp);

CREATE INDEX IF NOT EXISTS idx_openaq_alert_severity
ON openaq_anomaly_alerts(severity);
