{{ config(
    materialized='incremental',
    unique_key='encounter_sk',
    incremental_strategy='merge',
    merge_update_columns=['updated_at', 'length_of_stay', 'cost', 'outcome', 'readmission_flag']
) }}

/*
  fact_encounter - Encounter Fact Table
  
  Grain: One row per encounter
  Surrogate key: encounter_sk
  Foreign keys: patient_sk, facility_sk, date_sk (admit), date_sk (discharge)
  Measures: length_of_stay, cost, readmission_flag, satisfaction
  Based on: stg_encounter + stg_hospital_encounters
*/

with encounters as (
    select
        e.encounter_id,
        e.patient_id,
        e.source_system,
        e.location_id as facility_id,
        e.class_code,
        e.class_display,
        e.service_type,
        e.priority,
        e.start_datetime,
        e.end_datetime,
        e.ingested_at as created_at,
        e.ingested_at as updated_at
    from {{ ref('stg_encounter') }} e
    where e.status = 'finished'
    {% if is_incremental() %}
    and e.ingested_at >= (select coalesce(max(updated_at), cast('1970-01-01' as timestamp)) from {{ this }})
    {% endif %}
),

patient_dim as (
    select patient_sk, patient_id, source_system
    from {{ ref('dim_patient') }}
    where is_current = true
),

facility_dim as (
    select facility_sk, facility_id, source_system
    from {{ ref('dim_facility') }}
    where is_current = true
),

admit_date as (
    select date_sk, date_actual
    from {{ ref('dim_date') }}
),

discharge_date as (
    select date_sk, date_actual
    from {{ ref('dim_date') }}
),

-- Get cost/readmission data from hospital encounters
hosp_encounters as (
    select
        he.row_id,
        he.patient_id,
        he.length_of_stay,
        he.cost,
        he.readmission_flag,
        he.outcome,
        he.satisfaction
    from {{ ref('stg_hospital_encounters') }} he
),

final as (
    select
        -- Surrogate key
        md5(concat(e.encounter_id, '|', e.source_system)) as encounter_sk,
        -- Foreign keys
        pd.patient_sk,
        fd.facility_sk,
        ad.date_sk as admit_date_sk,
        dd.date_sk as discharge_date_sk,
        -- Degenerate dimensions
        e.encounter_id,
        e.class_code,
        e.class_display,
        e.service_type,
        e.priority,
        -- Measures
        coalesce(he.length_of_stay, 
            datediff('day', e.start_datetime::timestamp, e.end_datetime::timestamp)) as length_of_stay,
        he.cost,
        he.readmission_flag,
        he.outcome,
        he.satisfaction,
        -- Timestamps
        e.start_datetime as encounter_start_ts,
        e.end_datetime as encounter_end_ts,
        e.created_at,
        e.updated_at
    from encounters e
    left join patient_dim pd
        on e.patient_id = pd.patient_id
        and e.source_system = pd.source_system
    left join facility_dim fd
        on e.facility_id = fd.facility_id
        and e.source_system = fd.source_system
    left join admit_date ad
        on cast(e.start_datetime as date) = ad.date_actual
    left join discharge_date dd
        on cast(e.end_datetime as date) = dd.date_actual
    left join hosp_encounters he
        on e.patient_id = he.patient_id
        and cast(e.start_datetime as date) = cast(he.row_id as date)
)

select * from final