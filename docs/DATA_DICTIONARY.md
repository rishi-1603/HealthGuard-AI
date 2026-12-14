# HealthGuard 360 - Data Dictionary

## Overview

This document provides a comprehensive reference for all tables, columns, and relationships in the HealthGuard 360 data platform across Bronze, Silver, and Gold layers.

---

## Bronze Layer (Raw Immutable)

### `bronze_encounters`
Raw immutable hospital encounter records ingested from operational CSV and streaming sources.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `batch_id` | VARCHAR(64) | NO | Unique batch identifier (SHA-256 based) |
| `ingestion_date` | DATE | NO | Date of ingestion (YYYY-MM-DD) |
| `source_system` | VARCHAR(50) | NO | Source system identifier |
| `source_file` | VARCHAR(255) | YES | Original source file path |
| `row_hash` | VARCHAR(64) | NO | SHA-256 hash of source record |
| `record_number` | INTEGER | NO | Sequential row number in source |
| `Patient_ID` | VARCHAR(50) | NO | Source patient identifier |
| `Age` | INTEGER | YES | Patient age at encounter |
| `Gender` | VARCHAR(20) | YES | Patient gender |
| `Condition` | VARCHAR(100) | YES | Primary diagnosis |
| `Procedure` | VARCHAR(100) | YES | Procedure performed |
| `Cost` | DECIMAL(12,2) | YES | Encounter cost |
| `Length_of_Stay` | INTEGER | YES | Length of stay in days |
| `Readmission` | VARCHAR(10) | YES | Readmission flag (Yes/No) |
| `Outcome` | VARCHAR(20) | YES | Clinical outcome |
| `Satisfaction` | INTEGER | YES | Satisfaction score (1-5) |
| `ingested_at` | TIMESTAMPTZ | NO | Ingestion timestamp |
| `_bronze_loaded_at` | TIMESTAMPTZ | NO | Bronze load timestamp |
| `_bronze_batch_id` | VARCHAR(64) | NO | Bronze batch identifier |

**Indexes**: Primary key on `(batch_id, row_hash)`, index on `ingestion_date`, `source_system`

---

### `bronze_patients`
Raw FHIR Patient resources from Synthea bundles.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `batch_id` | VARCHAR(64) | NO | Batch identifier |
| `ingestion_date` | DATE | NO | Ingestion date |
| `source_system` | VARCHAR(50) | NO | Source system (EPIC, CERNER, etc.) |
| `resource_id` | VARCHAR(100) | NO | FHIR resource ID |
| `patient_id` | VARCHAR(50) | NO | Native patient ID |
| `native_id` | VARCHAR(100) | NO | Native system identifier |
| `gender` | VARCHAR(20) | YES | Gender (Male/Female/Other) |
| `birth_date` | DATE | YES | Date of birth |
| `region` | VARCHAR(100) | YES | Geographic region |
| `insurance` | VARCHAR(100) | YES | Insurance provider |
| `source_system` | VARCHAR(50) | NO | Source system |
| `ingested_at` | TIMESTAMPTZ | NO | Ingestion timestamp |

---

### `bronze_encounters` (FHIR)
Raw FHIR Encounter resources.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `batch_id` | VARCHAR(64) | NO | Batch identifier |
| `encounter_id` | VARCHAR(100) | NO | FHIR Encounter ID |
| `status` | VARCHAR(20) | YES | Encounter status |
| `class_code` | VARCHAR(20) | YES | FHIR class code (IMP, AMB, EMER, etc.) |
| `class_display` | VARCHAR(100) | YES | Class display name |
| `patient_id` | VARCHAR(50) | NO | Patient reference |
| `period_start` | TIMESTAMPTZ | YES | Encounter start |
| `period_end` | TIMESTAMPTZ | YES | Encounter end |
| `service_type` | VARCHAR(50) | YES | Service type |
| `priority` | VARCHAR(20) | YES | Priority code |
| `location_id` | VARCHAR(100) | YES | Location reference |
| `source_system` | VARCHAR(50) | NO | Source system |
| `ingested_at` | TIMESTAMPTZ | NO | Ingestion timestamp |

---

### `bronze_conditions`
Raw FHIR Condition resources.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `batch_id` | VARCHAR(64) | NO | Batch identifier |
| `condition_id` | VARCHAR(100) | NO | FHIR Condition ID |
| `clinical_status_code` | VARCHAR(20) | YES | Clinical status |
| `verification_status_code` | VARCHAR(20) | YES | Verification status |
| `category_code` | VARCHAR(50) | YES | Category code |
| `code_code` | VARCHAR(20) | YES | Condition code (ICD-10/SNOMED) |
| `code_display` | VARCHAR(200) | YES | Human-readable display |
| `subject_patient_id` | VARCHAR(50) | NO | Patient reference |
| `encounter_id` | VARCHAR(100) | YES | Encounter reference |
| `onset_datetime` | TIMESTAMPTZ | YES | Onset date/time |
| `abatement_datetime` | TIMESTAMPTZ | YES | Abatement date/time |
| `recorded_date` | TIMESTAMPTZ | YES | Recorded date |
| `source_system` | VARCHAR(50) | NO | Source system |
| `ingested_at` | TIMESTAMPTZ | NO | Ingestion timestamp |

---

### `bronze_observations`
Raw FHIR Observation resources.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `batch_id` | VARCHAR(64) | NO | Batch identifier |
| `observation_id` | VARCHAR(100) | NO | FHIR Observation ID |
| `status` | VARCHAR(20) | YES | Observation status |
| `code_code` | VARCHAR(20) | YES | LOINC code |
| `code_display` | VARCHAR(200) | YES | Display name |
| `subject_patient_id` | VARCHAR(50) | NO | Patient reference |
| `encounter_id` | VARCHAR(100) | YES | Encounter reference |
| `effective_datetime` | TIMESTAMPTZ | YES | Effective date/time |
| `value_quantity_value` | DECIMAL | YES | Numeric value |
| `value_quantity_unit` | VARCHAR(50) | YES | UCUM unit |
| `value_string` | TEXT | YES | String value |
| `value_boolean` | BOOLEAN | YES | Boolean value |
| `source_system` | VARCHAR(50) | NO | Source system |
| `ingested_at` | TIMESTAMPTZ | NO | Ingestion timestamp |

---

### `bronze_hospital_encounters`
Hospital operational encounter data from CSV.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `_row_id` | INTEGER | NO | Row identifier |
| `Patient_ID` | INTEGER | NO | Patient identifier |
| `Age` | INTEGER | YES | Age |
| `Gender` | VARCHAR(10) | YES | Gender |
| `Condition` | VARCHAR(100) | YES | Clinical condition |
| `Procedure` | VARCHAR(100) | YES | Procedure name |
| `Cost` | DECIMAL | YES | Cost |
| `Length_of_Stay` | INTEGER | YES | Length of stay (days) |
| `Readmission` | VARCHAR(10) | YES | Readmission flag |
| `Outcome` | VARCHAR(20) | YES | Clinical outcome |
| `Satisfaction` | INTEGER | YES | Satisfaction (1-5) |
| `_ingested_at` | TIMESTAMPTZ | NO | Ingestion timestamp |

---

## Silver Layer (Cleaned, Validated)

### `silver_encounters`
Cleaned and validated encounter records.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `encounter_id` | VARCHAR(100) | NO | Primary key |
| `patient_id` | VARCHAR(50) | NO | FK to patient |
| `encounter_id` | VARCHAR(100) | NO | Encounter identifier |
| `status` | VARCHAR(20) | NO | Encounter status |
| `class_code` | VARCHAR(20) | NO | Encounter class |
| `class_display` | VARCHAR(100) | NO | Class display |
| `service_type` | VARCHAR(50) | YES | Service type |
| `priority` | VARCHAR(20) | YES | Priority |
| `start_datetime` | TIMESTAMPTZ | NO | Encounter start |
| `end_datetime` | TIMESTAMPTZ | YES | Encounter end |
| `admit_source` | VARCHAR(50) | YES | Admission source |
| `discharge_disposition` | VARCHAR(50) | YES | Discharge disposition |
| `length_of_stay` | INTEGER | YES | Length of stay (days) |
| `cost` | DECIMAL(12,2) | YES | Cost |
| `readmission_flag` | INTEGER | NO | Readmission flag (0/1) |
| `outcome` | VARCHAR(20) | YES | Clinical outcome |
| `satisfaction` | INTEGER | YES | Satisfaction (1-5) |
| `age_band` | VARCHAR(20) | YES | Age group |
| `_silver_loaded_at` | TIMESTAMPTZ | NO | Silver load timestamp |
| `_dq_passed` | INTEGER | NO | DQ pass flag (0/1) |

**Indexes**: PK on `encounter_id`, index on `patient_id`, `start_datetime`, `condition`

---

### `silver_patients`
Cleaned patient demographics.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `patient_id` | VARCHAR(50) | NO | Primary key |
| `native_id` | VARCHAR(100) | NO | Native ID |
| `gender` | VARCHAR(20) | NO | Gender |
| `birth_date` | DATE | NO | Birth date |
| `age` | INTEGER | NO | Current age |
| `age_band` | VARCHAR(20) | YES | Age band |
| `region` | VARCHAR(100) | YES | Region |
| `insurance` | VARCHAR(100) | YES | Insurance |
| `source_system` | VARCHAR(50) | NO | Source system |
| `_silver_loaded_at` | TIMESTAMPTZ | NO | Silver load timestamp |
| `_dq_passed` | INTEGER | NO | DQ pass flag |

---

### `silver_conditions`
Cleaned clinical conditions.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `condition_id` | VARCHAR(100) | NO | Primary key |
| `patient_id` | VARCHAR(50) | NO | FK to patient |
| `encounter_id` | VARCHAR(100) | YES | FK to encounter |
| `code` | VARCHAR(20) | NO | ICD-10/SNOMED code |
| `code_display` | VARCHAR(200) | NO | Display name |
| `clinical_status` | VARCHAR(20) | YES | Clinical status |
| `verification_status` | VARCHAR(20) | YES | Verification status |
| `category` | VARCHAR(50) | YES | Category |
| `onset_datetime` | TIMESTAMPTZ | YES | Onset date/time |
| `abatement_datetime` | TIMESTAMPTZ | YES | Abatement date/time |
| `recorded_date` | TIMESTAMPTZ | NO | Recorded date |
| `severity` | VARCHAR(20) | YES | Severity |
| `body_site` | VARCHAR(100) | YES | Body site |
| `_silver_loaded_at` | TIMESTAMPTZ | NO | Silver load timestamp |
| `_dq_passed` | INTEGER | NO | DQ pass flag |

---

### `silver_observations`
Cleaned clinical observations.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `observation_id` | VARCHAR(100) | NO | Primary key |
| `patient_id` | VARCHAR(50) | NO | FK to patient |
| `encounter_id` | VARCHAR(100) | YES | FK to encounter |
| `code` | VARCHAR(20) | NO | LOINC code |
| `code_display` | VARCHAR(200) | NO | Display name |
| `category` | VARCHAR(50) | YES | Category |
| `status` | VARCHAR(20) | NO | Status |
| `effective_datetime` | TIMESTAMPTZ | NO | Effective date/time |
| `value_quantity_value` | DECIMAL | YES | Numeric value |
| `value_quantity_unit` | VARCHAR(50) | YES | UCUM unit |
| `interpretation` | VARCHAR(20) | YES | NORMAL/HIGH/LOW |
| `reference_range_low` | DECIMAL | YES | Ref range low |
| `reference_range_high` | DECIMAL | YES | Ref range high |
| `body_site` | VARCHAR(50) | YES | Body site |
| `_silver_loaded_at` | TIMESTAMPTZ | NO | Silver load timestamp |
| `_dq_passed` | INTEGER | NO | DQ pass flag |

---

### `silver_quarantine`
Records that failed data quality checks.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `quarantine_id` | BIGSERIAL | NO | Primary key |
| `quarantined_at` | TIMESTAMPTZ | NO | Quarantine timestamp |
| `patient_id` | VARCHAR(50) | YES | Patient ID |
| `raw_payload_json` | JSONB | NO | Original record |
| `quarantine_reason` | TEXT | NO | Violation details |
| `severity` | VARCHAR(20) | NO | CRITICAL/WARNING |
| `reprocessed_flag` | INTEGER | NO | 0=pending, 1=resolved |
| `reprocessed_at` | TIMESTAMPTZ | YES | Resolution timestamp |
| `reprocessed_by` | VARCHAR(100) | YES | Resolver identity |

---

### `silver_encounters` (Hospital)
Hospital encounter data in silver layer.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `encounter_id` | INTEGER | NO | Primary key |
| `patient_id` | INTEGER | NO | Patient ID |
| `age` | INTEGER | NO | Age |
| `gender` | VARCHAR(20) | NO | Gender |
| `condition` | VARCHAR(100) | NO | Condition |
| `procedure_name` | VARCHAR(100) | YES | Procedure |
| `cost` | DECIMAL | YES | Cost |
| `length_of_stay` | INTEGER | NO | LOS days |
| `readmission_flag` | INTEGER | NO | Readmission (0/1) |
| `outcome` | VARCHAR(20) | NO | Outcome |
| `satisfaction` | INTEGER | NO | Satisfaction |
| `_silver_loaded_at` | TIMESTAMPTZ | NO | Load timestamp |

---

## Gold Layer (Analytics Marts)

### `dim_patient` (SCD Type 2)
Patient dimension with slowly changing dimensions.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `patient_sk` | BIGINT | NO | Surrogate key (PK) |
| `patient_id` | VARCHAR(50) | NO | Natural key |
| `native_id` | VARCHAR(100) | NO | Native ID |
| `source_system` | VARCHAR(50) | NO | Source system |
| `gender` | VARCHAR(20) | YES | Gender |
| `birth_date` | DATE | YES | Birth date |
| `region` | VARCHAR(100) | YES | Region |
| `insurance` | VARCHAR(100) | YES | Insurance |
| `marital_status` | VARCHAR(20) | YES | Marital status |
| `race` | VARCHAR(50) | YES | Race |
| `ethnicity` | VARCHAR(50) | YES | Ethnicity |
| `valid_from` | TIMESTAMPTZ | NO | SCD2 valid from |
| `valid_to` | TIMESTAMPTZ | NO | SCD2 valid to (9999-12-31 = current) |
| `is_current` | BOOLEAN | NO | Current record flag |
| `created_at` | TIMESTAMPTZ | NO | Created timestamp |
| `updated_at` | TIMESTAMPTZ | NO | Last update timestamp |

---

### `dim_condition` (SCD Type 2)
Condition dimension with SCD Type 2.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `condition_sk` | BIGINT | NO | Surrogate key |
| `condition_id` | VARCHAR(100) | NO | Natural key |
| `source_system` | VARCHAR(50) | NO | Source system |
| `code` | VARCHAR(20) | NO | ICD-10/SNOMED code |
| `code_system` | VARCHAR(50) | YES | Code system |
| `display` | VARCHAR(200) | YES | Display name |
| `category` | VARCHAR(50) | YES | Category |
| `severity` | VARCHAR(20) | YES | Severity |
| `body_site` | VARCHAR(100) | YES | Body site |
| `valid_from` | TIMESTAMPTZ | NO | SCD2 valid from |
| `valid_to` | TIMESTAMPTZ | NO | SCD2 valid to |
| `is_current` | BOOLEAN | NO | Current flag |

---

### `dim_facility` (SCD Type 2)
Healthcare facility dimension.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `facility_sk` | BIGINT | NO | Surrogate key |
| `facility_id` | VARCHAR(100) | NO | Natural key |
| `name` | VARCHAR(200) | YES | Facility name |
| `facility_type` | VARCHAR(50) | YES | Type |
| `network` | VARCHAR(100) | YES | Health network |
| `valid_from` | TIMESTAMPTZ | NO | SCD2 valid from |
| `valid_to` | TIMESTAMPTZ | NO | SCD2 valid to |
| `is_current` | BOOLEAN | NO | Current flag |

---

### `dim_date`
Date dimension (2020-2035).

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `date_sk` | INTEGER | NO | YYYYMMDD integer (PK) |
| `date_actual` | DATE | NO | Actual date |
| `year` | INTEGER | NO | Year |
| `quarter` | INTEGER | NO | Quarter (1-4) |
| `month` | INTEGER | NO | Month (1-12) |
| `month_name` | VARCHAR(20) | NO | Month name |
| `day_of_month` | INTEGER | NO | Day of month |
| `day_of_week` | INTEGER | NO | Day of week (0=Sun) |
| `day_name` | VARCHAR(20) | NO | Day name |
| `is_weekend` | BOOLEAN | NO | Weekend flag |
| `is_holiday` | BOOLEAN | NO | Holiday flag |
| `year_month` | VARCHAR(7) | NO | YYYY-MM |
| `fiscal_year` | INTEGER | NO | Fiscal year |
| `fiscal_month` | INTEGER | NO | Fiscal month |

---

### `fact_encounter`
Encounter fact table.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `encounter_sk` | VARCHAR(64) | NO | MD5 hash PK |
| `patient_sk` | BIGINT | YES | FK to dim_patient |
| `facility_sk` | BIGINT | YES | FK to dim_facility |
| `admit_date_sk` | INTEGER | YES | FK to dim_date (admit) |
| `discharge_date_sk` | INTEGER | YES | FK to dim_date (discharge) |
| `encounter_id` | VARCHAR(100) | NO | Natural key |
| `class_code` | VARCHAR(20) | YES | Encounter class |
| `length_of_stay` | INTEGER | YES | LOS days |
| `cost` | DECIMAL(12,2) | YES | Cost |
| `readmission_flag` | INTEGER | YES | Readmission (0/1) |
| `outcome` | VARCHAR(20) | YES | Outcome |
| `encounter_start_ts` | TIMESTAMPTZ | YES | Start timestamp |
| `encounter_end_ts` | TIMESTAMPTZ | YES | End timestamp |

---

### `fact_observation`
Observation fact table.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `observation_sk` | VARCHAR(64) | NO | PK |
| `patient_sk` | BIGINT | YES | FK to dim_patient |
| `encounter_sk` | VARCHAR(64) | YES | FK to fact_encounter |
| `condition_sk` | BIGINT | YES | FK to dim_condition |
| `obs_date_sk` | INTEGER | YES | FK to dim_date |
| `observation_id` | VARCHAR(100) | NO | Natural key |
| `code` | VARCHAR(20) | NO | LOINC code |
| `value_numeric` | DECIMAL | YES | Numeric value |
| `unit` | VARCHAR(50) | YES | UCUM unit |
| `interpretation` | VARCHAR(20) | YES | NORMAL/LOW/HIGH |
| `observation_ts` | TIMESTAMPTZ | YES | Observation timestamp |

---

### `fact_pipeline_run`
Pipeline execution audit.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `pipeline_run_sk` | VARCHAR(64) | NO | PK |
| `run_date_sk` | INTEGER | YES | FK to dim_date |
| `run_id` | VARCHAR(100) | NO | Airflow run ID |
| `batch_id` | VARCHAR(64) | NO | Batch ID |
| `pipeline_name` | VARCHAR(100) | NO | Pipeline name |
| `layer` | VARCHAR(20) | NO | bronze/silver/gold |
| `status` | VARCHAR(20) | NO | success/failed/running |
| `duration_seconds` | DECIMAL | YES | Duration |
| `records_processed` | INTEGER | YES | Records processed |
| `records_failed` | INTEGER | YES | Records failed |
| `data_quality_score` | DECIMAL | YES | DQ score |
| `start_ts` | TIMESTAMPTZ | YES | Start time |
| `end_ts` | TIMESTAMPTZ | YES | End time |

---

### `fact_data_quality`
Data quality metrics per rule execution.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `data_quality_sk` | VARCHAR(64) | NO | PK |
| `quality_date_sk` | INTEGER | YES | FK to dim_date |
| `pipeline_run_sk` | VARCHAR(64) | YES | FK to fact_pipeline_run |
| `run_id` | VARCHAR(100) | NO | Run ID |
| `batch_id` | VARCHAR(64) | NO | Batch ID |
| `rule_name` | VARCHAR(100) | NO | Rule name |
| `rule_type` | VARCHAR(20) | NO | validity/completeness/uniqueness/referential |
| `layer` | VARCHAR(20) | NO | bronze/silver/gold |
| `resource_type` | VARCHAR(50) | NO | FHIR resource type |
| `total_records` | INTEGER | NO | Total evaluated |
| `passed_records` | INTEGER | NO | Passed |
| `failed_records` | INTEGER | NO | Failed |
| `quarantined_records` | INTEGER | NO | Quarantined |
| `quality_score` | DECIMAL | NO | 0-100 score |
| `threshold` | DECIMAL | NO | Pass threshold |

---

## Mart Tables (Analytics)

### `mart_patient_summary`
Patient-level summary mart.

| Column | Type | Description |
|--------|------|-------------|
| `patient_id` | VARCHAR(50) | PK - one row per patient |
| `age` | INTEGER | Current age |
| `age_band` | VARCHAR | 0-17, 18-34, 35-49, 50-64, 65-79, 80+ |
| `gender` | VARCHAR | Male/Female/Other/Unknown |
| `total_encounters` | INTEGER | Total encounters |
| `total_conditions` | INTEGER | Distinct conditions |
| `total_observations` | INTEGER | Total vitals/labs |
| `first_encounter_date` | DATE | First encounter |
| `last_encounter_date` | DATE | Most recent encounter |

---

### `mart_encounter_utilization`
Daily encounter utilization by class.

| Column | Type | Description |
|--------|------|-------------|
| `service_date` | DATE | Service date |
| `encounter_class` | VARCHAR | inpatient/outpatient/emergency/home_health/other |
| `encounter_count` | INTEGER | Encounter count |
| `distinct_patients` | INTEGER | Unique patients |
| `avg_length_minutes` | DECIMAL | Avg LOS minutes |

---

### `mart_observation_trends`
Daily observation trends by LOINC code.

| Column | Type | Description |
|--------|------|-------------|
| `obs_date` | DATE | Observation date |
| `code` | VARCHAR | LOINC code |
| `unit` | VARCHAR | UCUM unit |
| `obs_count` | INTEGER | Observation count |
| `avg_value` | DECIMAL | Average value |
| `min_value` | DECIMAL | Min value |
| `max_value` | DECIMAL | Max value |

---

### `mart_patient_summary`
Patient summary mart.

| Column | Type | Description |
|--------|------|-------------|
| `patient_id` | VARCHAR(50) | PK |
| `age` | INTEGER | Age |
| `age_band` | VARCHAR | Age group |
| `gender` | VARCHAR | Gender |
| `total_encounters` | INTEGER | Total encounters |
| `total_conditions` | INTEGER | Distinct conditions |
| `total_observations` | INTEGER | Total observations |
| `first_encounter_date` | DATE | First encounter |
| `last_encounter_date` | DATE | Last encounter |

---

### `mart_encounter_utilization`
Encounter utilization mart.

| Column | Type | Description |
|--------|------|-------------|
| `service_date` | DATE | Service date |
| `encounter_class` | VARCHAR | inpatient/outpatient/emergency/home_health/other |
| `encounter_count` | INTEGER | Encounter count |
| `distinct_patients` | INTEGER | Unique patients |
| `avg_length_minutes` | DECIMAL | Avg LOS minutes |

---

### `mart_observation_trends`
Observation trends mart.

| Column | Type | Description |
|--------|------|-------------|
| `obs_date` | DATE | Observation date |
| `code` | VARCHAR | LOINC code |
| `unit` | VARCHAR | UCUM unit |
| `obs_count` | INTEGER | Observation count |
| `avg_value` | DECIMAL | Average value |
| `min_value` | DECIMAL | Min value |
| `max_value` | DECIMAL | Max value |

---

### `dim_patient_demographics`
Legacy patient demographics dimension.

| Column | Type | Description |
|--------|------|-------------|
| `patient_id` | VARCHAR(50) | PK |
| `age` | INTEGER | Age |
| `age_band` | VARCHAR | Age group |
| `gender` | VARCHAR | Gender |

---

### `fct_hospital_admissions`
Hospital admissions fact table.

| Column | Type | Description |
|--------|------|-------------|
| `patient_id` | VARCHAR | PK |
| `age` | INTEGER | Age |
| `age_band` | VARCHAR | Age band |
| `gender` | VARCHAR | Gender |
| `condition` | VARCHAR | Condition |
| `procedure_name` | VARCHAR | Procedure |
| `cost` | DECIMAL | Cost |
| `length_of_stay` | INTEGER | LOS days |
| `cost_per_day` | DECIMAL | Cost per day |
| `readmission_flag` | INTEGER | Readmission flag |
| `outcome` | VARCHAR | Outcome |
| `satisfaction` | INTEGER | Satisfaction |

---

### `fct_readmission_analysis`
Readmission analysis fact.

| Column | Type | Description |
|--------|------|-------------|
| `patient_id` | VARCHAR | PK |
| `age` | INTEGER | Age |
| `age_band` | VARCHAR | Age band |
| `gender` | VARCHAR | Gender |
| `condition` | VARCHAR | Condition |
| `readmission_flag` | INTEGER | Readmission flag |

---

## Audit & Lineage Tables

### `pipeline_runs`
Pipeline execution audit log.

| Column | Type | Description |
|--------|------|-------------|
| `run_id` | VARCHAR | PK |
| `batch_id` | VARCHAR | Batch ID |
| `pipeline_name` | VARCHAR | Pipeline name |
| `layer` | VARCHAR | bronze/silver/gold |
| `status` | VARCHAR | success/failed/running |
| `start_ts` | TIMESTAMPTZ | Start timestamp |
| `end_ts` | TIMESTAMPTZ | End timestamp |
| `records_processed` | INTEGER | Records processed |
| `records_failed` | INTEGER | Records failed |
| `data_quality_score` | DECIMAL | DQ score |
| `error_message` | TEXT | Error if failed |

---

### `data_quality_results`
Data quality rule execution results.

| Column | Type | Description |
|--------|------|-------------|
| `run_id` | VARCHAR | Run ID |
| `batch_id` | VARCHAR | Batch ID |
| `rule_name` | VARCHAR | Rule name |
| `rule_type` | VARCHAR | validity/completeness/uniqueness/referential |
| `layer` | VARCHAR | bronze/silver/gold |
| `resource_type` | VARCHAR | FHIR resource type |
| `total_records` | INTEGER | Total evaluated |
| `passed_records` | INTEGER | Passed |
| `failed_records` | INTEGER | Failed |
| `quarantined_records` | INTEGER | Quarantined |
| `quality_score` | DECIMAL | Score (0-100) |
| `threshold` | DECIMAL | Pass threshold |
| `details` | JSONB | Failure details |

---

## Key Relationships

```
dim_patient (1) ──────< fact_encounter (>1)
dim_patient (1) ──────< fact_observation (>1)
dim_patient (1) ──────< dim_condition (>1)  [via patient_id]
dim_condition (1) ────< fact_observation (>1)
dim_facility (1) ──────< fact_encounter (>1)
dim_date (1) ──────────< fact_encounter (2) [admit, discharge]
dim_date (1) ──────────< fact_observation (>1)
dim_date (1) ──────────< fact_pipeline_run (>1)
dim_date (1) ──────────< fact_data_quality (>1)
fact_pipeline_run (1) <──< fact_data_quality (>1)
fact_encounter (1) ────< fact_observation (>1)
```

---

## Column Naming Conventions

| Pattern | Convention |
|---------|------------|
| Primary Keys | `<table>_sk` (surrogate) or `<entity>_id` (natural) |
| Foreign Keys | `<referenced_table>_sk` or `<entity>_id` |
| Timestamps | `*_at` (TIMESTAMPTZ) |
| Dates | `*_date` (DATE) or `*_sk` (surrogate integer) |
| Flags | `*_flag` (INTEGER 0/1) or `is_*` (BOOLEAN) |
| Counts | `*_count` (INTEGER) |
| Amounts | `*_cost`, `*_amount` (DECIMAL(12,2)) |
| Ratios/Rates | `*_rate`, `*_pct` (DECIMAL) |

---

## Data Quality Thresholds

| Pillar | Threshold | Severity if Breached |
|--------|-----------|---------------------|
| Validity | ≥ 98% | CRITICAL |
| Completeness | ≥ 95% | HIGH |
| Uniqueness | ≥ 99% | HIGH |
| Referential Integrity | 100% | CRITICAL |
| Freshness (lag) | ≤ 24h | WARNING |
| Freshness (lag) | ≤ 48h | CRITICAL |

---

## Change Log

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-12-14 | Initial release |

---

*Document Version: 1.0 | Last Updated: 2026-12-14 | Owner: Data Engineering*