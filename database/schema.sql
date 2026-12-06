CREATE TABLE IF NOT EXISTS monitoring_stations (
 station_id TEXT PRIMARY KEY, station_name TEXT NOT NULL, city TEXT,
 latitude REAL, longitude REAL, data_source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS upload_batches (
 upload_id TEXT PRIMARY KEY, filename TEXT NOT NULL, imported_at TEXT NOT NULL,
 record_count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS historical_readings (
 reading_id INTEGER PRIMARY KEY, station_id TEXT NOT NULL, timestamp TEXT NOT NULL,
 pm25 REAL, pm10 REAL, temperature REAL, humidity REAL, source TEXT NOT NULL,
 latitude REAL, longitude REAL, upload_id TEXT,
 UNIQUE(station_id,timestamp,source),
 FOREIGN KEY(station_id) REFERENCES monitoring_stations(station_id)
);
CREATE TABLE IF NOT EXISTS simulated_readings (
 reading_id INTEGER PRIMARY KEY, station_id TEXT NOT NULL, timestamp TEXT NOT NULL,
 pm25 REAL NOT NULL, pm10 REAL NOT NULL, temperature REAL NOT NULL,
 humidity REAL NOT NULL, device_status TEXT NOT NULL, latitude REAL, longitude REAL
);
CREATE TABLE IF NOT EXISTS predictions (
 prediction_id INTEGER PRIMARY KEY, station_id TEXT NOT NULL, prediction_timestamp TEXT NOT NULL,
 target_date TEXT NOT NULL, predicted_pm25 REAL NOT NULL, predicted_class INTEGER, model_name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alerts (
 alert_id INTEGER PRIMARY KEY, station_id TEXT NOT NULL, alert_type TEXT NOT NULL,
 severity TEXT NOT NULL, message TEXT NOT NULL, value REAL NOT NULL,
 threshold REAL NOT NULL, timestamp TEXT NOT NULL, source TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_hist_time ON historical_readings(timestamp);
CREATE INDEX IF NOT EXISTS idx_hist_station_time ON historical_readings(station_id,timestamp);
CREATE INDEX IF NOT EXISTS idx_sim_time ON simulated_readings(timestamp);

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
    UNIQUE(sensor_id, timestamp, pollutant)
);

CREATE INDEX IF NOT EXISTS idx_openaq_station_time
ON openaq_readings(station, timestamp);

CREATE INDEX IF NOT EXISTS idx_openaq_pollutant_time
ON openaq_readings(pollutant, timestamp);

