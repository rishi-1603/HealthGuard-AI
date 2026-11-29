{{ config(materialized='table') }}

with patients as (
    select
        patient_id,
        gender,
        birth_date,
        date_trunc('year', birth_date::date)::date as birth_year
    from {{ ref('stg_patient') }}
),
encounters as (
    select
        patient_id,
        count(*) as total_encounters,
        count(distinct case when encounter_class = 'inpatient' then encounter_id end) as inpatient_count,
        count(distinct case when encounter_class = 'outpatient' then encounter_id end) as outpatient_count,
        count(distinct case when encounter_class = 'emergency' then encounter_id end) as emergency_count,
        min(service_date) as first_encounter_date,
        max(service_date) as last_encounter_date,
        sum(length_minutes) as total_length_minutes,
        avg(length_minutes) as avg_length_minutes
    from {{ ref('int_patient_encounters') }}
    group by patient_id
),
conditions as (
    select
        patient_id,
        count(distinct condition_id) as total_conditions,
        count(distinct case when clinical_status = 'active' then condition_id end) as active_conditions
    from {{ ref('stg_condition') }}
    group by patient_id
),
observations as (
    select
        patient_id,
        count(distinct observation_id) as total_observations
    from {{ ref('stg_observation') }}
    group by patient_id
),
age_calc as (
    select
        patient_id,
        floor(date_diff('year', birth_date::date, current_date)) as age,
        case
            when floor(date_diff('year', birth_date::date, current_date)) <= 17 then '0-17'
            when floor(date_diff('year', birth_date::date, current_date)) <= 34 then '18-34'
            when floor(date_diff('year', birth_date::date, current_date)) <= 49 then '35-49'
            when floor(date_diff('year', birth_date::date, current_date)) <= 64 then '50-64'
            when floor(date_diff('year', birth_date::date, current_date)) <= 79 then '65-79'
            else '80+'
        end as age_band
    from patients
)
select
    p.patient_id,
    a.age,
    a.age_band,
    p.gender,
    coalesce(e.total_encounters, 0) as total_encounters,
    coalesce(e.inpatient_count, 0) as inpatient_count,
    coalesce(e.outpatient_count, 0) as outpatient_count,
    coalesce(e.emergency_count, 0) as emergency_count,
    e.first_encounter_date,
    e.last_encounter_date,
    e.total_length_minutes,
    e.avg_length_minutes,
    coalesce(c.total_conditions, 0) as total_conditions,
    coalesce(c.active_conditions, 0) as active_conditions,
    coalesce(o.total_observations, 0) as total_observations,
    current_timestamp as mart_updated_at
from patients p
left join age_calc a on p.patient_id = a.patient_id
left join encounters e on p.patient_id = e.patient_id
left join conditions c on p.patient_id = c.patient_id
left join observations o on p.patient_id = o.patient_id