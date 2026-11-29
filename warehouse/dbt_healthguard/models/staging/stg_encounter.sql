{{ config(materialized='view') }}

with source as (
    select * from {{ source('raw_fhir', 'bronze_encounters') }}
),
renamed as (
    select
        encounter_id,
        status,
        class_code,
        class_display,
        subject_patient_id as patient_id,
        period_start as start_datetime,
        period_end as end_datetime,
        service_type_code as service_type,
        priority_code as priority,
        location_id,
        service_provider_id,
        source_system,
        batch_id,
        ingested_at
    from source
)
select * from renamed