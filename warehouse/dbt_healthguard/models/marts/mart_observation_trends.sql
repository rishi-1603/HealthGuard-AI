{{ config(materialized='table') }}

with observations as (
    select
        effective_datetime::date as obs_date,
        code,
        unit,
        count(*) as obs_count,
        avg(value::double) as avg_value,
        min(value::double) as min_value,
        max(value::double) as max_value,
        count(distinct patient_id) as distinct_patients
    from {{ ref('stg_observation') }}
    where value is not null
      and code is not null
      and unit is not null
    group by obs_date, code, unit
)
select
    obs_date,
    code,
    unit,
    obs_count,
    avg_value,
    min_value,
    max_value,
    distinct_patients,
    current_timestamp as mart_updated_at
from observations