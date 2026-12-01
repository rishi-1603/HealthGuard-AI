{{ config(
    materialized='table',
    unique_key='pipeline_run_sk'
) }}

/*
  fact_pipeline_run - Pipeline Execution Fact Table (placeholder for audit data)
  
  Grain: One row per pipeline run
  Surrogate key: pipeline_run_sk
  Foreign keys: date_sk (run date)
  Measures: duration_seconds, records_processed, records_failed, data_quality_score
  
  NOTE: This is a placeholder. Actual audit data will come from Airflow/operational DB.
*/

with pipeline_runs as (
    select
        'run_' || row_number() over () as run_id,
        'batch_' || row_number() over () as batch_id,
        'healthguard_fhir_pipeline' as pipeline_name,
        'silver' as layer,
        'success' as status,
        current_timestamp as start_ts,
        current_timestamp as end_ts,
        0 as records_processed,
        0 as records_failed,
        100.0 as data_quality_score,
        null as error_message,
        current_timestamp as created_at,
        current_timestamp as updated_at
    from generate_series(1, 5)
),

run_date as (
    select date_sk, date_actual
    from {{ ref('dim_date') }}
),

final as (
    select
        -- Surrogate key
        md5(concat(pr.run_id, '|', pr.batch_id)) as pipeline_run_sk,
        -- Foreign key
        d.date_sk as run_date_sk,
        -- Degenerate dimensions
        pr.run_id,
        pr.batch_id,
        pr.pipeline_name,
        pr.layer,
        pr.status,
        -- Measures
        case
            when pr.end_ts is not null and pr.start_ts is not null
            then extract(epoch from (pr.end_ts - pr.start_ts))
        end as duration_seconds,
        pr.records_processed,
        pr.records_failed,
        pr.data_quality_score,
        -- Timestamps
        pr.start_ts,
        pr.end_ts,
        pr.created_at,
        pr.updated_at
    from pipeline_runs pr
    left join run_date d
        on cast(pr.start_ts as date) = d.date_actual
)

select * from final