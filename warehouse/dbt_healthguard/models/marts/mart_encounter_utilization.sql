{{ config(materialized='table') }}

with encounters as (
    select
        service_date,
        encounter_class,
        count(distinct encounter_id) as encounter_count,
        count(distinct patient_id) as distinct_patients,
        sum(length_minutes) as total_length_minutes,
        avg(length_minutes) as avg_length_minutes
    from {{ ref('int_patient_encounters') }}
    group by service_date, encounter_class
)
select
    service_date,
    encounter_class,
    encounter_count,
    distinct_patients,
    total_length_minutes,
    avg_length_minutes,
    current_timestamp as mart_updated_at
from encounters