{{ config(
    materialized='incremental',
    unique_key='patient_sk',
    incremental_strategy='merge',
    merge_update_columns=['valid_to', 'is_current', 'updated_at']
) }}

/*
  dim_patient - SCD Type 2 Patient Dimension
  
  Surrogate key: patient_sk
  Natural key: patient_id + source_system
  Tracks: demographics changes over time
  Based on: stg_patient (patient_id, native_id, gender, birth_date, region, insurance, source_system)
*/

with source_patients as (
    select
        patient_id,
        native_id,
        source_system,
        gender,
        birth_date,
        region,
        insurance,
        md5(concat(patient_id, '|', source_system)) as patient_hash,
        current_timestamp as created_at,
        current_timestamp as updated_at
    from {{ ref('stg_patient') }}
    {% if is_incremental() %}
    where current_timestamp >= (select coalesce(max(updated_at), cast('1970-01-01' as timestamp)) from {{ this }})
    {% endif %}
),

{% if is_incremental() %}
current_dim as (
    select
        patient_sk,
        patient_id,
        source_system,
        patient_hash,
        gender,
        birth_date,
        region,
        insurance,
        native_id,
        valid_from,
        valid_to,
        is_current,
        created_at,
        updated_at
    from {{ this }}
    where is_current = true
),

staged as (
    select
        sp.patient_id,
        sp.native_id,
        sp.source_system,
        sp.patient_hash,
        sp.gender,
        sp.birth_date,
        sp.region,
        sp.insurance,
        sp.created_at,
        sp.updated_at,
        case
            when cd.patient_sk is null then 'NEW'
            when cd.gender != sp.gender
              or cd.birth_date != sp.birth_date
              or cd.region != sp.region
              or cd.insurance != sp.insurance
              or cd.native_id != sp.native_id
            then 'CHANGED'
            else 'UNCHANGED'
        end as change_type,
        cd.patient_sk as existing_sk
    from source_patients sp
    left join current_dim cd
        on sp.patient_hash = cd.patient_hash
)

select
    coalesce(existing_sk, row_number() over (order by patient_id) + coalesce((select max(patient_sk) from {{ this }}), 0)) as patient_sk,
    patient_id,
    native_id,
    source_system,
    gender,
    birth_date,
    region,
    insurance,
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
    patient_sk,
    patient_id,
    native_id,
    source_system,
    gender,
    birth_date,
    region,
    insurance,
    valid_from,
    valid_to,
    is_current,
    created_at,
    updated_at
from current_dim
where patient_sk not in (select existing_sk from staged where change_type = 'CHANGED')

{% else %}
-- First run: insert all as current records
select
    row_number() over (order by patient_id) as patient_sk,
    patient_id,
    native_id,
    source_system,
    gender,
    birth_date,
    region,
    insurance,
    created_at as valid_from,
    cast('9999-12-31 23:59:59' as timestamp) as valid_to,
    true as is_current,
    created_at,
    updated_at
from source_patients
{% endif %}