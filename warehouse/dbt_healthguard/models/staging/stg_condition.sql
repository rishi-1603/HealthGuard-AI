{{ config(materialized='view') }}

with source as (
    select * from {{ source('raw_fhir', 'bronze_conditions') }}
),
renamed as (
    select
        condition_id,
        clinical_status_code as clinical_status,
        verification_status_code as verification_status,
        category_code as category,
        code_code as code,
        code_display as code_display,
        subject_patient_id as patient_id,
        encounter_id,
        onset_datetime,
        abatement_datetime,
        recorded_date,
        source_system,
        batch_id,
        ingested_at
    from source
)
select * from renamed