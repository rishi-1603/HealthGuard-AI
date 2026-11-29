import sqlite3
import duckdb
import pandas as pd

# Connect to SQLite
sqlite_conn = sqlite3.connect('warehouse/healthguard_warehouse.db')

# Connect to DuckDB (separate file for dbt)
duckdb_conn = duckdb.connect('warehouse/healthguard_warehouse.duckdb')

# Tables to export for dbt sources
export_tables = [
    ('bronze_encounters', 'raw_hospital'),
    ('silver_encounters', 'raw_hospital'),
]

print("Available tables:")
for t in sqlite_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
    tname = t[0]
    count = sqlite_conn.execute(f'SELECT COUNT(*) FROM {tname}').fetchone()[0]
    print(f'  {tname}: {count} rows')

# Create DuckDB tables from SQLite data
for tname, schema in export_tables:
    count = sqlite_conn.execute(f'SELECT COUNT(*) FROM {tname}').fetchone()[0]
    if count > 0:
        print(f"Exporting {tname} ({count} rows) to {schema}...")
        # Read data from SQLite
        df = sqlite_conn.execute(f'SELECT * FROM {tname}').fetchall()
        cols = [desc[0] for desc in sqlite_conn.execute(f'SELECT * FROM {tname} LIMIT 1').description]
        # Create pandas DataFrame and register with DuckDB
        pdf = pd.DataFrame(df, columns=cols)
        duckdb_conn.register('temp_df', pdf)
        # DuckDB doesn't support CREATE SCHEMA in SQLite mode, but does in native mode
        duckdb_conn.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
        duckdb_conn.execute(f"CREATE OR REPLACE TABLE {schema}.{tname} AS SELECT * FROM temp_df")
        print(f"  Created {schema}.{tname} in DuckDB with {count} rows")

# Create proper placeholder FHIR tables with correct schema for staging models
fhir_tables = {
    'bronze_patients': [
        'patient_id', 'native_id', 'gender', 'birth_date', 'region', 'insurance', 'source_system', 
        'batch_id', 'source_line', 'resource_type', 'resource_id', 'resource_version', 
        'source_last_updated', 'ingested_at', 'raw_payload', 'parse_status'
    ],
    'bronze_encounters': [
        'encounter_id', 'status', 'class_code', 'class_display', 'subject_patient_id', 
        'period_start', 'period_end', 'service_type_code', 'priority_code', 
        'location_id', 'service_provider_id', 'source_system', 'batch_id', 'source_line',
        'resource_type', 'resource_id', 'resource_version', 'source_last_updated', 
        'ingested_at', 'raw_payload', 'parse_status'
    ],
    'bronze_conditions': [
        'condition_id', 'clinical_status_code', 'verification_status_code', 'category_code', 
        'code_code', 'code_display', 'subject_patient_id', 'encounter_id', 
        'onset_datetime', 'abatement_datetime', 'recorded_date', 'source_system', 
        'batch_id', 'source_line', 'resource_type', 'resource_id', 'resource_version', 
        'source_last_updated', 'ingested_at', 'raw_payload', 'parse_status'
    ],
    'bronze_observations': [
        'observation_id', 'status', 'code_code', 'code_display', 'subject_patient_id', 
        'encounter_id', 'effective_datetime', 'value_quantity_value', 'value_quantity_unit', 
        'value_quantity_system', 'value_quantity_code', 'source_system', 'batch_id', 'source_line',
        'resource_type', 'resource_id', 'resource_version', 'source_last_updated', 
        'ingested_at', 'raw_payload', 'parse_status'
    ],
}

print("Creating FHIR placeholder tables with correct schemas...")
for tname, cols in fhir_tables.items():
    duckdb_conn.execute(f"CREATE SCHEMA IF NOT EXISTS raw_fhir")
    # Create table with proper columns (all nullable)
    col_defs = ", ".join([f"{c} VARCHAR" for c in cols])
    duckdb_conn.execute(f"CREATE SCHEMA IF NOT EXISTS raw_fhir")
    duckdb_conn.execute(f"CREATE OR REPLACE TABLE raw_fhir.{tname} ({col_defs})")
    print(f"Created raw_fhir.{tname} with {len(cols)} columns")

# Also create the raw_hospital schema and tables
duckdb_conn.execute("CREATE SCHEMA IF NOT EXISTS raw_hospital")
duckdb_conn.execute("CREATE TABLE IF NOT EXISTS raw_hospital.bronze_encounters (dummy INTEGER)")

# Also export some of the existing gold tables as reference
reference_tables = [
    ('gold_condition_mart', 'analytics'),
    ('gold_age_band_mart', 'analytics'),
    ('gold_gender_mart', 'analytics'),
    ('gold_outcome_mart', 'analytics'),
    ('gold_daily_summary', 'analytics'),
]
for tname, schema in reference_tables:
    count = sqlite_conn.execute(f'SELECT COUNT(*) FROM {tname}').fetchone()[0]
    if count > 0:
        print(f"Exporting {tname} ({count} rows) to {schema}...")
        df = sqlite_conn.execute(f'SELECT * FROM {tname}').fetchall()
        cols = [desc[0] for desc in sqlite_conn.execute(f'SELECT * FROM {tname} LIMIT 1').description]
        pdf = pd.DataFrame(df, columns=cols)
        duckdb_conn.register('temp_df', pdf)
        duckdb_conn.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
        duckdb_conn.execute(f"CREATE OR REPLACE TABLE {schema}.{tname} AS SELECT * FROM temp_df")
        print(f"  Created {schema}.{tname} in DuckDB with {count} rows")

print("Export complete")