{{ config(materialized='view') }}

with source as (
    select * from {{ source('raw_fhir', 'bronze_observations') }}
),
renamed as (
    select
        observation_id,
        status,
        code_code as code,
        code_display as code_display,
        subject_patient_id as patient_id,
        encounter_id,
        effective_datetime,
        value_quantity_value as value,
        value_quantity_unit as unit,
        value_quantity_system as unit_system,
        value_quantity_code as unit_code,
        source_system,
        batch_id,
        ingested_at
    from source
)
select * from renamed