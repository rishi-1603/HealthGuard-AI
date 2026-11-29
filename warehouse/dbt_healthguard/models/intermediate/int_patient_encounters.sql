{{ config(materialized='table') }}

with encounters as (
    select
        encounter_id,
        patient_id,
        status,
        class_code,
        class_display,
        start_datetime,
        end_datetime,
        service_type,
        priority
    from {{ ref('stg_encounter') }}
    where status = 'finished'
),
patient_encounters as (
    select
        e.patient_id,
        e.encounter_id,
        e.start_datetime,
        e.end_datetime,
        e.class_code,
        e.class_display,
        e.service_type,
        datediff('minute', e.start_datetime::timestamp, e.end_datetime::timestamp) as length_minutes,
        date_trunc('day', e.start_datetime::timestamp)::date as service_date,
        case
            when e.class_code = 'IMP' then 'inpatient'
            when e.class_code = 'AMB' then 'outpatient'
            when e.class_code = 'EMER' then 'emergency'
            when e.class_code = 'HH' then 'home_health'
            else 'other'
        end as encounter_class
    from encounters e
)
select * from patient_encounters