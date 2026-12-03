-- HealthGuard EHR Operational Database Schema
-- This schema represents the operational PostgreSQL database for EHR updates
-- Debezium CDC will capture changes from these tables via WAL

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================================================
-- SCHEMA: public (EHR operational tables)
-- ============================================================================

-- Patients table
CREATE TABLE IF NOT EXISTS patients (
    patient_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_system VARCHAR(50) NOT NULL,
    native_id VARCHAR(100) NOT NULL,
    gender VARCHAR(20),
    birth_date DATE,
    region VARCHAR(100),
    insurance VARCHAR(100),
    marital_status VARCHAR(20),
    race VARCHAR(50),
    ethnicity VARCHAR(50),
    preferred_language VARCHAR(10),
    deceased_flag BOOLEAN DEFAULT FALSE,
    deceased_date DATE,
    address_line1 VARCHAR(255),
    address_line2 VARCHAR(255),
    city VARCHAR(100),
    state VARCHAR(50),
    postal_code VARCHAR(20),
    country VARCHAR(50) DEFAULT 'US',
    phone VARCHAR(20),
    email VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_patient_source_native UNIQUE (source_system, native_id)
);

-- Indexes for patients
CREATE INDEX IF NOT EXISTS idx_patients_source_system ON patients(source_system);
CREATE INDEX IF NOT EXISTS idx_patients_birth_date ON patients(birth_date);
CREATE INDEX IF NOT EXISTS idx_patients_updated_at ON patients(updated_at);
CREATE INDEX IF NOT EXISTS idx_patients_deleted ON patients(is_deleted) WHERE is_deleted = FALSE;

-- Encounters table
CREATE TABLE IF NOT EXISTS encounters (
    encounter_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_system VARCHAR(50) NOT NULL,
    native_id VARCHAR(100) NOT NULL,
    patient_id UUID NOT NULL REFERENCES patients(patient_id),
    status VARCHAR(20) NOT NULL DEFAULT 'planned',
    class_code VARCHAR(10),
    class_display VARCHAR(100),
    service_type_code VARCHAR(50),
    service_type_display VARCHAR(100),
    priority_code VARCHAR(10),
    priority_display VARCHAR(100),
    period_start TIMESTAMPTZ NOT NULL,
    period_end TIMESTAMPTZ,
    location_id UUID,
    location_name VARCHAR(255),
    service_provider_id UUID,
    admit_source_code VARCHAR(10),
    admit_source_display VARCHAR(100),
    discharge_disposition_code VARCHAR(10),
    discharge_disposition_display VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_encounter_source_native UNIQUE (source_system, native_id)
);

-- Indexes for encounters
CREATE INDEX IF NOT EXISTS idx_encounters_patient_id ON encounters(patient_id);
CREATE INDEX IF NOT EXISTS idx_encounters_source_system ON encounters(source_system);
CREATE INDEX IF NOT EXISTS idx_encounters_period_start ON encounters(period_start);
CREATE INDEX IF NOT EXISTS idx_encounters_status ON encounters(status);
CREATE INDEX IF NOT EXISTS idx_encounters_updated_at ON encounters(updated_at);
CREATE INDEX IF NOT EXISTS idx_encounters_deleted ON encounters(is_deleted) WHERE is_deleted = FALSE;

-- Conditions table
CREATE TABLE IF NOT EXISTS conditions (
    condition_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_system VARCHAR(50) NOT NULL,
    native_id VARCHAR(100) NOT NULL,
    patient_id UUID NOT NULL REFERENCES patients(patient_id),
    encounter_id UUID REFERENCES encounters(encounter_id),
    clinical_status_code VARCHAR(20),
    clinical_status_display VARCHAR(100),
    verification_status_code VARCHAR(20),
    verification_status_display VARCHAR(100),
    category_code VARCHAR(50),
    category_display VARCHAR(100),
    code_code VARCHAR(20) NOT NULL,
    code_display VARCHAR(255) NOT NULL,
    code_system VARCHAR(50) DEFAULT 'ICD-10-CM',
    onset_datetime TIMESTAMPTZ,
    abatement_datetime TIMESTAMPTZ,
    recorded_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    severity_code VARCHAR(20),
    severity_display VARCHAR(100),
    body_site_code VARCHAR(20),
    body_site_display VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_condition_source_native UNIQUE (source_system, native_id)
);

-- Indexes for conditions
CREATE INDEX IF NOT EXISTS idx_conditions_patient_id ON conditions(patient_id);
CREATE INDEX IF NOT EXISTS idx_conditions_encounter_id ON conditions(encounter_id);
CREATE INDEX IF NOT EXISTS idx_conditions_code ON conditions(code_code);
CREATE INDEX IF NOT EXISTS idx_conditions_clinical_status ON conditions(clinical_status_code);
CREATE INDEX IF NOT EXISTS idx_conditions_updated_at ON conditions(updated_at);
CREATE INDEX IF NOT EXISTS idx_conditions_deleted ON conditions(is_deleted) WHERE is_deleted = FALSE;

-- Observations table
CREATE TABLE IF NOT EXISTS observations (
    observation_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_system VARCHAR(50) NOT NULL,
    native_id VARCHAR(100) NOT NULL,
    patient_id UUID NOT NULL REFERENCES patients(patient_id),
    encounter_id UUID REFERENCES encounters(encounter_id),
    status VARCHAR(20) NOT NULL DEFAULT 'final',
    code_code VARCHAR(20) NOT NULL,
    code_display VARCHAR(255),
    code_system VARCHAR(50) DEFAULT 'LOINC',
    category_code VARCHAR(50),
    category_display VARCHAR(100),
    effective_datetime TIMESTAMPTZ NOT NULL,
    issued_datetime TIMESTAMPTZ,
    value_quantity_value NUMERIC,
    value_quantity_unit VARCHAR(50),
    value_quantity_system VARCHAR(100),
    value_quantity_code VARCHAR(50),
    value_codeable_concept_code VARCHAR(20),
    value_codeable_concept_display VARCHAR(255),
    value_string TEXT,
    value_boolean BOOLEAN,
    interpretation_code VARCHAR(20),
    interpretation_display VARCHAR(100),
    reference_range_low NUMERIC,
    reference_range_high NUMERIC,
    reference_range_unit VARCHAR(50),
    body_site_code VARCHAR(20),
    body_site_display VARCHAR(100),
    method_code VARCHAR(20),
    method_display VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_deleted BOOLEAN DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT uq_observation_source_native UNIQUE (source_system, native_id)
);

-- Indexes for observations
CREATE INDEX IF NOT EXISTS idx_observations_patient_id ON observations(patient_id);
CREATE INDEX IF NOT EXISTS idx_observations_encounter_id ON observations(encounter_id);
CREATE INDEX IF NOT EXISTS idx_observations_code ON observations(code_code);
CREATE INDEX IF NOT EXISTS idx_observations_effective_datetime ON observations(effective_datetime);
CREATE INDEX IF NOT EXISTS idx_observations_status ON observations(status);
CREATE INDEX IF NOT EXISTS idx_observations_updated_at ON observations(updated_at);
CREATE INDEX IF NOT EXISTS idx_observations_deleted ON observations(is_deleted) WHERE is_deleted = FALSE;

-- ============================================================================
-- CDC METADATA TABLE
-- ============================================================================

-- Table to track CDC sync status
CREATE TABLE IF NOT EXISTS cdc_sync_status (
    table_name VARCHAR(100) PRIMARY KEY,
    last_processed_lsn pg_lsn,
    last_processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    records_synced BIGINT DEFAULT 0,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- TRIGGER FUNCTION FOR UPDATED_AT
-- ============================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply updated_at triggers
DROP TRIGGER IF EXISTS update_patients_updated_at ON patients;
CREATE TRIGGER update_patients_updated_at
    BEFORE UPDATE ON patients
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_encounters_updated_at ON encounters;
CREATE TRIGGER update_encounters_updated_at
    BEFORE UPDATE ON encounters
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_conditions_updated_at ON conditions;
CREATE TRIGGER update_conditions_updated_at
    BEFORE UPDATE ON conditions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_observations_updated_at ON observations;
CREATE TRIGGER update_observations_updated_at
    BEFORE UPDATE ON observations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- SOFT DELETE TRIGGER
-- ============================================================================

CREATE OR REPLACE FUNCTION soft_delete_trigger()
RETURNS TRIGGER AS $$
BEGIN
    NEW.is_deleted = TRUE;
    NEW.deleted_at = NOW();
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Soft delete triggers (convert DELETE to UPDATE)
-- Note: In production, you might use RULES instead for better performance
DROP TRIGGER IF EXISTS patients_soft_delete ON patients;
CREATE TRIGGER patients_soft_delete
    INSTEAD OF DELETE ON patients
    FOR EACH ROW EXECUTE FUNCTION soft_delete_trigger();

DROP TRIGGER IF EXISTS encounters_soft_delete ON encounters;
CREATE TRIGGER encounters_soft_delete
    INSTEAD OF DELETE ON encounters
    FOR EACH ROW EXECUTE FUNCTION soft_delete_trigger();

DROP TRIGGER IF EXISTS conditions_soft_delete ON conditions;
CREATE TRIGGER conditions_soft_delete
    INSTEAD OF DELETE ON conditions
    FOR EACH ROW EXECUTE FUNCTION soft_delete_trigger();

DROP TRIGGER IF EXISTS observations_soft_delete ON observations;
CREATE TRIGGER observations_soft_delete
    INSTEAD OF DELETE ON observations
    FOR EACH ROW EXECUTE FUNCTION soft_delete_trigger();

-- ============================================================================
-- GRANT PERMISSIONS FOR DEBEZIUM USER
-- ============================================================================

-- Create Debezium replication user (run as superuser)
-- This is typically done via: CREATE USER debezium WITH REPLICATION PASSWORD 'debezium_pass';
-- GRANT SELECT ON ALL TABLES IN SCHEMA public TO debezium;
-- ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO debezium;

-- ============================================================================
-- INITIAL SAMPLE DATA (for testing)
-- ============================================================================

INSERT INTO patients (source_system, native_id, gender, birth_date, region, insurance, created_at, updated_at)
VALUES
    ('EPIC', 'PAT-001', 'M', '1980-01-15', 'Northeast', 'Blue Cross', NOW(), NOW()),
    ('CERNER', 'PAT-002', 'F', '1992-03-22', 'Midwest', 'Aetna', NOW(), NOW()),
    ('EPIC', 'PAT-003', 'F', '1975-11-08', 'South', 'Medicare', NOW(), NOW())
ON CONFLICT (source_system, native_id) DO NOTHING;

INSERT INTO encounters (source_system, native_id, patient_id, status, class_code, class_display, service_type_code, period_start, period_end, location_id, location_name, created_at, updated_at)
SELECT
    'EPIC', 'ENC-001', p.patient_id, 'finished', 'IMP', 'Inpatient', 'INPATIENT',
    NOW() - INTERVAL '10 days', NOW() - INTERVAL '8 days',
    uuid_generate_v4(), 'Main Hospital', NOW(), NOW()
FROM patients p WHERE p.native_id = 'PAT-001' AND p.source_system = 'EPIC'
ON CONFLICT (source_system, native_id) DO NOTHING;

INSERT INTO conditions (source_system, native_id, patient_id, encounter_id, code_code, code_display, clinical_status_code, verification_status_code, category_code, severity_code, onset_datetime, recorded_date, created_at, updated_at)
SELECT
    'EPIC', 'COND-001', p.patient_id, e.encounter_id, 'I10', 'Essential hypertension',
    'active', 'confirmed', 'problem-list-item', 'moderate',
    NOW() - INTERVAL '1 year', NOW(), NOW(), NOW()
FROM patients p
JOIN encounters e ON e.patient_id = p.patient_id
WHERE p.native_id = 'PAT-001' AND p.source_system = 'EPIC'
ON CONFLICT (source_system, native_id) DO NOTHING;

INSERT INTO observations (source_system, native_id, patient_id, encounter_id, code_code, code_display, category_code, effective_datetime, value_quantity_value, value_quantity_unit, status, created_at, updated_at)
SELECT
    'EPIC', 'OBS-001', p.patient_id, e.encounter_id, '8480-6', 'Systolic blood pressure',
    'vital-signs', NOW(), 120, 'mmHg', 'final', NOW(), NOW()
FROM patients p
JOIN encounters e ON e.patient_id = p.patient_id
WHERE p.native_id = 'PAT-001' AND p.source_system = 'EPIC'
ON CONFLICT (source_system, native_id) DO NOTHING;