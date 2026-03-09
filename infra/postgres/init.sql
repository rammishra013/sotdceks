-- Vibra360 / Opex360 v2 — Full Database Schema
-- PostgreSQL 16 + TimescaleDB + pgvector + pgcrypto

-- ═══════════════════════════════════════════════════
-- Extensions
-- ═══════════════════════════════════════════════════
CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

-- ═══════════════════════════════════════════════════
-- Layer 1: Identity & Security
-- ═══════════════════════════════════════════════════
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    email_verified BOOLEAN DEFAULT FALSE,
    profile_image_url TEXT,
    phone TEXT,
    approval_status TEXT DEFAULT 'pending',
    approved_by UUID,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE roles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE permissions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code TEXT UNIQUE NOT NULL
);

CREATE TABLE role_permissions (
    role_id UUID REFERENCES roles(id),
    permission_id UUID REFERENCES permissions(id),
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE user_roles (
    user_id UUID REFERENCES users(id),
    role_id UUID REFERENCES roles(id),
    PRIMARY KEY (user_id, role_id)
);

CREATE TABLE email_otps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    email TEXT NOT NULL,
    otp_hash TEXT NOT NULL,
    purpose TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    used BOOLEAN DEFAULT FALSE,
    attempts INT DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE password_reset_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    token_hash TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    used BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    login_time TIMESTAMPTZ DEFAULT now(),
    logout_time TIMESTAMPTZ,
    ip_address TEXT,
    user_agent TEXT,
    refresh_token_hash TEXT,
    is_active BOOLEAN DEFAULT TRUE
);

CREATE TABLE user_access_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    requested_role TEXT NOT NULL,
    justification TEXT,
    status TEXT DEFAULT 'pending',
    reviewed_by UUID REFERENCES users(id),
    reviewed_at TIMESTAMPTZ,
    rejection_reason TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    type TEXT,
    title TEXT NOT NULL,
    message TEXT,
    severity TEXT DEFAULT 'info',
    read BOOLEAN DEFAULT FALSE,
    read_at TIMESTAMPTZ,
    entity_type TEXT,
    entity_id UUID,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE user_preferences (
    user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    preferences JSONB NOT NULL DEFAULT '{"theme":"dark","unit_hz":true,"session_timeout_minutes":30,"notifications":{"analysis_complete":true,"report_generated":true,"data_upload":true,"security_alerts":true}}',
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- ═══════════════════════════════════════════════════
-- Layer 2: Organization & Access Control
-- ═══════════════════════════════════════════════════
CREATE TABLE organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE user_organizations (
    user_id UUID REFERENCES users(id),
    organization_id UUID REFERENCES organizations(id),
    PRIMARY KEY (user_id, organization_id)
);

-- ═══════════════════════════════════════════════════
-- Layer 3: Assets & Sensors
-- ═══════════════════════════════════════════════════
CREATE TABLE assets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID REFERENCES organizations(id),
    parent_id UUID REFERENCES assets(id),
    asset_type TEXT NOT NULL,
    name TEXT NOT NULL,
    code TEXT,
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE user_asset_access (
    user_id UUID REFERENCES users(id),
    asset_id UUID REFERENCES assets(id),
    PRIMARY KEY (user_id, asset_id)
);

CREATE TABLE sensors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    asset_id UUID REFERENCES assets(id),
    sensor_type TEXT,
    axis TEXT,
    unit TEXT,
    metadata JSONB
);

-- ═══════════════════════════════════════════════════
-- Layer 4: Raw Data Ingestion (Immutable)
-- ═══════════════════════════════════════════════════
CREATE TABLE data_batches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    asset_id UUID REFERENCES assets(id),
    measurement_date DATE NOT NULL,
    source TEXT DEFAULT 'MANUAL',
    created_by_user_id UUID REFERENCES users(id),
    overall_checksum TEXT,
    spectra_checksum TEXT,
    time_checksum TEXT,
    status TEXT DEFAULT 'pending',
    record_count INT,
    error_message TEXT,
    ingested_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE (asset_id, measurement_date)
);

CREATE TABLE ingestion_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    batch_id UUID REFERENCES data_batches(id),
    user_id UUID REFERENCES users(id),
    file_type TEXT,
    original_filename TEXT,
    file_size_bytes BIGINT,
    rows_parsed INT,
    rows_inserted INT,
    status TEXT,
    error_details TEXT,
    started_at TIMESTAMPTZ DEFAULT now(),
    completed_at TIMESTAMPTZ
);

-- Overall scalar measurements (TimescaleDB hypertable)
CREATE TABLE overall_measurements (
    time TIMESTAMPTZ NOT NULL,
    asset_id UUID NOT NULL,
    sensor_id UUID,
    channel INT,
    detection TEXT,
    value DOUBLE PRECISION,
    unit TEXT,
    batch_id UUID REFERENCES data_batches(id)
);
SELECT create_hypertable('overall_measurements', 'time');

-- Spectra measurements (TimescaleDB hypertable)
CREATE TABLE spectra_measurements (
    time TIMESTAMPTZ NOT NULL,
    asset_id UUID NOT NULL,
    sensor_id UUID,
    channel INT,
    frequency_hz DOUBLE PRECISION,
    amplitude DOUBLE PRECISION,
    batch_id UUID REFERENCES data_batches(id)
);
SELECT create_hypertable('spectra_measurements', 'time');

-- Time waveform metadata
CREATE TABLE time_waveform_metadata (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    asset_id UUID REFERENCES assets(id),
    sensor_id UUID REFERENCES sensors(id),
    channel INT,
    timestamp TIMESTAMPTZ,
    samples INT,
    sampling_rate_hz DOUBLE PRECISION,
    max_time DOUBLE PRECISION,
    data_type TEXT,
    unit TEXT,
    batch_id UUID REFERENCES data_batches(id),
    checksum TEXT
);

-- Time waveform signal (array storage)
CREATE TABLE time_waveform_data (
    waveform_id UUID REFERENCES time_waveform_metadata(id) PRIMARY KEY,
    signal DOUBLE PRECISION[]
);

-- ═══════════════════════════════════════════════════
-- Layer 5: Analysis & Computation (Versioned)
-- ═══════════════════════════════════════════════════
CREATE TABLE analysis_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    asset_id UUID REFERENCES assets(id),
    batch_id UUID REFERENCES data_batches(id),
    started_by_user_id UUID REFERENCES users(id),
    analysis_type TEXT,
    status TEXT DEFAULT 'pending',
    algorithm_version TEXT,
    config JSONB,
    created_at TIMESTAMPTZ DEFAULT now(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE derived_features (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_session_id UUID REFERENCES analysis_sessions(id),
    feature_name TEXT,
    feature_value DOUBLE PRECISION,
    unit TEXT,
    metadata JSONB
);

CREATE TABLE fault_diagnosis (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_session_id UUID REFERENCES analysis_sessions(id),
    fault_code TEXT,
    severity_level INT,
    score DOUBLE PRECISION,
    recommendation TEXT,
    details JSONB
);

CREATE TABLE bearing_assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_session_id UUID REFERENCES analysis_sessions(id),
    drive_end TEXT,
    overall_score DOUBLE PRECISION,
    condition_stage INT,
    condition_label TEXT,
    parameters JSONB,
    recommendation TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- ═══════════════════════════════════════════════════
-- Layer 6: AI & ML
-- ═══════════════════════════════════════════════════
CREATE TABLE ai_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_file TEXT,
    doc_type TEXT,
    chunk_index INT,
    text TEXT,
    embedding vector(384),
    organization_id UUID REFERENCES organizations(id),
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX ON ai_documents USING hnsw (embedding vector_l2_ops);

CREATE TABLE ai_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    analysis_session_id UUID REFERENCES analysis_sessions(id),
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE ai_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID REFERENCES ai_sessions(id),
    role TEXT,
    content TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE ml_models (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT,
    version TEXT,
    model_type TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE ml_predictions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_session_id UUID REFERENCES analysis_sessions(id),
    model_id UUID REFERENCES ml_models(id),
    prediction TEXT,
    confidence DOUBLE PRECISION
);

-- ═══════════════════════════════════════════════════
-- Layer 7: Reporting
-- ═══════════════════════════════════════════════════
CREATE TABLE reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_session_id UUID REFERENCES analysis_sessions(id),
    generated_by UUID REFERENCES users(id),
    format TEXT,
    status TEXT DEFAULT 'pending',
    storage_path TEXT,
    file_size_bytes BIGINT,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- ═══════════════════════════════════════════════════
-- Layer 8: Audit & Safety
-- ═══════════════════════════════════════════════════
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    action TEXT,
    entity_type TEXT,
    entity_id UUID,
    ip_address TEXT,
    timestamp TIMESTAMPTZ DEFAULT now(),
    metadata JSONB
);

-- ═══════════════════════════════════════════════════
-- Indexes
-- ═══════════════════════════════════════════════════
CREATE INDEX idx_assets_parent ON assets(parent_id);
CREATE INDEX idx_assets_org ON assets(organization_id);
CREATE INDEX idx_assets_type ON assets(asset_type);
CREATE INDEX idx_waveform_meta_asset ON time_waveform_metadata(asset_id, timestamp);
CREATE INDEX idx_waveform_meta_batch ON time_waveform_metadata(batch_id);
CREATE INDEX idx_analysis_asset ON analysis_sessions(asset_id, created_at DESC);
CREATE INDEX idx_analysis_batch ON analysis_sessions(batch_id);
CREATE INDEX idx_derived_session ON derived_features(analysis_session_id);
CREATE INDEX idx_fault_session ON fault_diagnosis(analysis_session_id);
CREATE INDEX idx_bearing_session ON bearing_assessments(analysis_session_id);
CREATE INDEX idx_reports_session ON reports(analysis_session_id);
CREATE INDEX idx_audit_user ON audit_logs(user_id, timestamp DESC);
CREATE INDEX idx_audit_action ON audit_logs(action, timestamp DESC);

-- ═══════════════════════════════════════════════════
-- Seed Data
-- ═══════════════════════════════════════════════════

-- Roles
INSERT INTO roles (name) VALUES ('admin'), ('engineer'), ('viewer'), ('developer');

-- Permissions
INSERT INTO permissions (code) VALUES
    ('UPLOAD_DATA'),
    ('RUN_ANALYSIS'),
    ('VIEW_REPORTS'),
    ('MANAGE_USERS'),
    ('MANAGE_DATA'),
    ('MANAGE_EQUIPMENT'),
    ('VIEW_DASHBOARD'),
    ('USE_AI'),
    ('MANAGE_AREAS');

-- Admin gets all permissions except MANAGE_AREAS
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
WHERE r.name = 'admin' AND p.code != 'MANAGE_AREAS';

-- Developer gets ALL permissions (superset of admin)
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permissions p WHERE r.name = 'developer';

-- Engineer gets most permissions
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
WHERE r.name = 'engineer' AND p.code IN ('UPLOAD_DATA', 'RUN_ANALYSIS', 'VIEW_REPORTS', 'MANAGE_DATA', 'MANAGE_EQUIPMENT', 'VIEW_DASHBOARD', 'USE_AI');

-- Viewer gets read-only permissions
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
WHERE r.name = 'viewer' AND p.code IN ('VIEW_REPORTS', 'VIEW_DASHBOARD', 'USE_AI');

-- Default organization
INSERT INTO organizations (name) VALUES ('Default Organization');

-- Seed admin user (password: Admin@123)
-- bcrypt hash of 'Admin@123'
INSERT INTO users (email, password_hash, full_name, is_active, email_verified, approval_status)
VALUES ('admin@vibra360.com', '$2b$12$LQv3c1yqBo9SkvXS7QTJPOoGT7eGz.DKFkPxDiOqxqYm1Gx.K4yOy', 'System Admin', TRUE, TRUE, 'approved');

INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id FROM users u, roles r WHERE u.email = 'admin@vibra360.com' AND r.name = 'admin';

INSERT INTO user_organizations (user_id, organization_id)
SELECT u.id, o.id FROM users u, organizations o WHERE u.email = 'admin@vibra360.com';

-- Seed developer user (password: D3v3l0p3r@Vibra!)
-- bcrypt hash of 'D3v3l0p3r@Vibra!' (rounds=12)
INSERT INTO users (email, password_hash, full_name, is_active, email_verified, approval_status)
VALUES ('developer@vibra360.com', '$2b$12$J4tuUqJwuByO/Yuci.3AM.mJqBLH/SfXrUZPtMJmnOpeaoUZlXDca', 'Platform Developer', TRUE, TRUE, 'approved');

INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id FROM users u, roles r WHERE u.email = 'developer@vibra360.com' AND r.name = 'developer';

INSERT INTO user_organizations (user_id, organization_id)
SELECT u.id, o.id FROM users u, organizations o WHERE u.email = 'developer@vibra360.com';
