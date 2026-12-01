{{ config(
    materialized='table',
    unique_key='data_quality_sk'
) }}

/*
  fact_data_quality - Data Quality Fact Table (placeholder for audit data)
  
  Grain: One row per quality rule execution per batch
  Surrogate key: data_quality_sk
  Foreign keys: date_sk, pipeline_run_sk
  Measures: passed_records, failed_records, quarantined_records, quality_score
  
  NOTE: This is a placeholder. Actual quality metrics will come from audit system.
  Currently computed from staging model completeness.
*/

with quality_results as (
    select
        'completeness_patient' as rule_name,
        'completeness' as rule_type,
        'silver' as layer,
        'Patient' as resource_type,
        'batch_1' as batch_id,
        'run_1' as run_id,
        count(*) as total_records,
        count(case when patient_id is not null and gender is not null and birth_date is not null then 1 end) as passed_records,
        count(case when patient_id is null or gender is null or birth_date is null then 1 end) as failed_records,
        0 as quarantined_records,
        round(100.0 * count(case when patient_id is not null and gender is not null and birth_date is not null then 1 end) / nullif(count(*), 0), 2) as quality_score,
        95.0 as threshold,
        '{}' as details,
        current_timestamp as created_at,
        current_timestamp as updated_at
    from {{ ref('stg_patient') }}
    
    union all
    
    select
        'completeness_encounter' as rule_name,
        'completeness' as rule_type,
        'silver' as layer,
        'Encounter' as resource_type,
        'batch_1' as batch_id,
        'run_1' as run_id,
        count(*) as total_records,
        count(case when encounter_id is not null and patient_id is not null and start_datetime is not null then 1 end) as passed_records,
        count(case when encounter_id is null or patient_id is null or start_datetime is null then 1 end) as failed_records,
        0 as quarantined_records,
        round(100.0 * count(case when encounter_id is not null and patient_id is not null and start_datetime is not null then 1 end) / nullif(count(*), 0), 2) as quality_score,
        95.0 as threshold,
        '{}' as details,
        current_timestamp as created_at,
        current_timestamp as updated_at
    from {{ ref('stg_encounter') }}
    
    union all
    
    select
        'completeness_condition' as rule_name,
        'completeness' as rule_type,
        'silver' as layer,
        'Condition' as resource_type,
        'batch_1' as batch_id,
        'run_1' as run_id,
        count(*) as total_records,
        count(case when condition_id is not null and patient_id is not null and code is not null then 1 end) as passed_records,
        count(case when condition_id is null or patient_id is null or code is null then 1 end) as failed_records,
        0 as quarantined_records,
        round(100.0 * count(case when condition_id is not null and patient_id is not null and code is not null then 1 end) / nullif(count(*), 0), 2) as quality_score,
        95.0 as threshold,
        '{}' as details,
        current_timestamp as created_at,
        current_timestamp as updated_at
    from {{ ref('stg_condition') }}
    
    union all
    
    select
        'completeness_observation' as rule_name,
        'completeness' as rule_type,
        'silver' as layer,
        'Observation' as resource_type,
        'batch_1' as batch_id,
        'run_1' as run_id,
        count(*) as total_records,
        count(case when observation_id is not null and patient_id is not null and code is not null then 1 end) as passed_records,
        count(case when observation_id is null or patient_id is null or code is null then 1 end) as failed_records,
        0 as quarantined_records,
        round(100.0 * count(case when observation_id is not null and patient_id is not null and code is not null then 1 end) / nullif(count(*), 0), 2) as quality_score,
        95.0 as threshold,
        '{}' as details,
        current_timestamp as created_at,
        current_timestamp as updated_at
    from {{ ref('stg_observation') }}
),

dq_date as (
    select date_sk, date_actual
    from {{ ref('dim_date') }}
),

pipeline_run_fact as (
    select pipeline_run_sk, run_id, batch_id
    from {{ ref('fact_pipeline_run') }}
),

final as (
    select
        -- Surrogate key
        md5(concat(qr.run_id, '|', qr.rule_name, '|', qr.resource_type)) as data_quality_sk,
        -- Foreign keys
        null as patient_sk,
        d.date_sk as quality_date_sk,
        prf.pipeline_run_sk,
        -- Degenerate dimensions
        qr.run_id,
        qr.batch_id,
        qr.rule_name,
        qr.rule_type,
        qr.layer,
        qr.resource_type,
        -- Measures
        qr.total_records,
        qr.passed_records,
        qr.failed_records,
        qr.quarantined_records,
        qr.quality_score,
        qr.threshold,
        qr.details,
        -- Timestamps
        qr.created_at,
        qr.updated_at
    from quality_results qr
    left join pipeline_run_fact prf
        on qr.run_id = prf.run_id
        and qr.batch_id = prf.batch_id
    left join dq_date d
        on cast(qr.created_at as date) = d.date_actual
)

select * from final
where quality_score is not null