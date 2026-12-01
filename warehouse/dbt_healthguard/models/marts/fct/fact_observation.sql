{{ config(
    materialized='incremental',
    unique_key='observation_sk',
    incremental_strategy='merge',
    merge_update_columns=['updated_at', 'value_numeric', 'value_text', 'status']
) }}

/*
  fact_observation - Observation Fact Table
  
  Grain: One row per observation (vital sign, lab result, etc.)
  Surrogate key: observation_sk
  Foreign keys: patient_sk, encounter_sk, condition_sk, date_sk
  Measures: value_numeric, value_text, interpretation
  Based on: stg_observation
*/

with observations as (
    select
        o.observation_id,
        o.patient_id,
        o.encounter_id,
        o.source_system,
        o.code,
        o.code_display as display,
        'vital_sign' as category,
        o.status,
        o.effective_datetime,
        o.value as value_numeric,
        o.unit,
        o.unit_code as unit_code,
        o.unit_system as unit_system,
        null as value_codeable_concept_code,
        null as value_codeable_concept_display,
        null as value_string,
        null as value_boolean,
        case
            when o.value is not null
                 and o.unit is not null
            then 'NORMAL'
        end as interpretation,
        null as reference_range_low,
        null as reference_range_high,
        null as reference_range_unit,
        null as body_site,
        null as method,
        current_timestamp as created_at,
        current_timestamp as updated_at
    from {{ ref('stg_observation') }} o
    {% if is_incremental() %}
    where current_timestamp >= (select coalesce(max(updated_at), cast('1970-01-01' as timestamp)) from {{ this }})
    {% endif %}
),

patient_dim as (
    select patient_sk, patient_id, source_system
    from {{ ref('dim_patient') }}
    where is_current = true
),

encounter_fact as (
    select encounter_sk, encounter_id
    from {{ ref('fact_encounter') }}
),

condition_dim as (
    select condition_sk, condition_id, source_system, code
    from {{ ref('dim_condition') }}
    where is_current = true
),

obs_date as (
    select date_sk, date_actual
    from {{ ref('dim_date') }}
),

final as (
    select
        -- Surrogate key
        md5(concat(o.observation_id, '|', o.source_system)) as observation_sk,
        -- Foreign keys
        pd.patient_sk,
        ef.encounter_sk,
        cd.condition_sk,
        d.date_sk as obs_date_sk,
        -- Degenerate dimensions
        o.observation_id,
        o.code,
        'LOINC' as code_system,
        o.display,
        o.category,
        o.status,
        o.body_site,
        o.method,
        -- Measures
        o.value_numeric,
        o.unit,
        o.unit_code as value_code,
        o.display as value_text,
        o.value_string,
        o.value_boolean,
        o.interpretation,
        o.reference_range_low,
        o.reference_range_high,
        o.reference_range_unit,
        -- Flags
        case
            when o.value_numeric is not null
                 and o.reference_range_low is not null
                 and o.reference_range_high is not null
            then case
                when o.value_numeric < o.reference_range_low then 'LOW'
                when o.value_numeric > o.reference_range_high then 'HIGH'
                else 'NORMAL'
            end
        end as interpretation_flag,
        -- Timestamps
        o.effective_datetime as observation_ts,
        null as issued_ts,
        o.created_at,
        o.updated_at
    from observations o
    left join patient_dim pd
        on o.patient_id = pd.patient_id
        and o.source_system = pd.source_system
    left join encounter_fact ef
        on o.encounter_id = ef.encounter_id
    left join condition_dim cd
        on o.code = cd.code
        and o.source_system = cd.source_system
    left join obs_date d
        on cast(o.effective_datetime as date) = d.date_actual
)

select * from final