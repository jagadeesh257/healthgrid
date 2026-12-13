CREATE TABLE IF NOT EXISTS hospitals (
    id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    district VARCHAR(120) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    total_beds INTEGER NOT NULL,
    available_beds INTEGER NOT NULL,
    icu_total INTEGER NOT NULL,
    icu_available INTEGER NOT NULL,
    er_wait_minutes DOUBLE PRECISION NOT NULL DEFAULT 15.0,
    ambulance_queue INTEGER NOT NULL DEFAULT 0,
    congestion_index DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    status VARCHAR(32) NOT NULL DEFAULT 'NORMAL',
    specialties JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS patient_events (
    id VARCHAR(64) PRIMARY KEY,
    patient_code VARCHAR(64) NOT NULL,
    age INTEGER NOT NULL,
    symptoms JSONB NOT NULL DEFAULT '[]'::jsonb,
    required_specialty VARCHAR(64) NOT NULL,
    heart_rate INTEGER NOT NULL,
    spo2 DOUBLE PRECISION NOT NULL,
    bp_systolic INTEGER NOT NULL,
    bp_diastolic INTEGER NOT NULL,
    temperature_c DOUBLE PRECISION NOT NULL,
    triage_level INTEGER NOT NULL,
    severity_score DOUBLE PRECISION NOT NULL,
    urgency_tier VARCHAR(32) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    recommended_hospital_id VARCHAR(64) REFERENCES hospitals(id),
    recommendation_score DOUBLE PRECISION,
    estimated_eta_min DOUBLE PRECISION,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS emergency_alerts (
    id VARCHAR(64) PRIMARY KEY,
    alert_type VARCHAR(64) NOT NULL,
    severity VARCHAR(32) NOT NULL,
    hospital_id VARCHAR(64),
    patient_event_id VARCHAR(64),
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
    acknowledged_by VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    acknowledged_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS hdfs_archive_logs (
    id VARCHAR(64) PRIMARY KEY,
    dataset VARCHAR(64) NOT NULL,
    hdfs_path VARCHAR(512) NOT NULL,
    record_count INTEGER NOT NULL,
    storage_backend VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_patient_events_created_at ON patient_events(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_emergency_alerts_ack ON emergency_alerts(acknowledged, created_at DESC);
