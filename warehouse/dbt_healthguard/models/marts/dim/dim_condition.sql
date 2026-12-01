{{ config(
    materialized='incremental',
    unique_key='condition_sk',
    incremental_strategy='merge',
    merge_update_columns=['valid_to', 'is_current', 'updated_at']
) }}

/*
  dim_condition - SCD Type 2 Condition Dimension
  
  Surrogate key: condition_sk
  Natural key: condition_id + source_system
  Tracks: condition code, display, category, clinical_status changes
  Based on: stg_condition (condition_id, code, code_display, clinical_status, verification_status, category, onset_datetime, abatement_datetime, recorded_date, source_system)
*/

with source_conditions as (
    select
        condition_id,
        source_system,
        code,
        code_display as display,
        category,
        clinical_status,
        verification_status,
        onset_datetime as onset_date,
        abatement_datetime as abatement_date,
        recorded_date,
        md5(concat(condition_id, '|', source_system)) as condition_hash,
        current_timestamp as created_at,
        current_timestamp as updated_at
    from {{ ref('stg_condition') }}
    {% if is_incremental() %}
    where current_timestamp >= (select coalesce(max(updated_at), cast('1970-01-01' as timestamp)) from {{ this }})
    {% endif %}
),

{% if is_incremental() %}
current_dim as (
    select *
    from {{ this }}
    where is_current = true
),

staged as (
    select
        sc.condition_id,
        sc.source_system,
        sc.condition_hash,
        sc.code,
        sc.display,
        sc.category,
        sc.clinical_status,
        sc.verification_status,
        sc.onset_date,
        sc.abatement_date,
        sc.recorded_date,
        sc.created_at,
        sc.updated_at,
        case
            when cd.condition_sk is null then 'NEW'
            when cd.code != sc.code
              or cd.display != sc.display
              or cd.category != sc.category
              or cd.clinical_status != sc.clinical_status
              or cd.verification_status != sc.verification_status
            then 'CHANGED'
            else 'UNCHANGED'
        end as change_type,
        cd.condition_sk as existing_sk
    from source_conditions sc
    left join current_dim cd
        on sc.condition_hash = cd.condition_hash
)

select
    coalesce(existing_sk, row_number() over (order by condition_id) + coalesce((select max(condition_sk) from {{ this }}), 0)) as condition_sk,
    condition_id,
    source_system,
    code,
    'ICD-10-CM' as code_system,
    display,
    category,
    'moderate' as severity,
    null as body_site,
    clinical_status,
    verification_status,
    onset_date,
    abatement_date,
    case
        when change_type = 'NEW' then created_at
        when change_type = 'CHANGED' then updated_at
        else valid_from
    end as valid_from,
    case
        when change_type = 'CHANGED' then updated_at - interval '1 second'
        else cast('9999-12-31 23:59:59' as timestamp)
    end as valid_to,
    case when change_type in ('NEW', 'CHANGED') then true else false end as is_current,
    created_at,
    updated_at
from staged
where change_type in ('NEW', 'CHANGED')

union all

select
    condition_sk,
    condition_id,
    source_system,
    code,
    code_system,
    display,
    category,
    severity,
    body_site,
    clinical_status,
    verification_status,
    onset_date,
    abatement_date,
    valid_from,
    valid_to,
    is_current,
    created_at,
    updated_at
from current_dim
where condition_sk not in (select existing_sk from staged where change_type = 'CHANGED')

{% else %}
-- First run: insert all as current records
select
    row_number() over (order by condition_id) as condition_sk,
    condition_id,
    source_system,
    code,
    'ICD-10-CM' as code_system,
    display,
    category,
    'moderate' as severity,
    null as body_site,
    clinical_status,
    verification_status,
    onset_date,
    abatement_date,
    created_at as valid_from,
    cast('9999-12-31 23:59:59' as timestamp) as valid_to,
    true as is_current,
    created_at,
    updated_at
from source_conditions
{% endif %}