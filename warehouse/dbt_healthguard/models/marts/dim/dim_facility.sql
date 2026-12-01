{{ config(
    materialized='incremental',
    unique_key='facility_sk',
    incremental_strategy='merge',
    merge_update_columns=['valid_to', 'is_current', 'updated_at']
) }}

/*
  dim_facility - SCD Type 2 Facility Dimension
  
  Surrogate key: facility_sk
  Natural key: location_id + source_system (from stg_encounter)
  Tracks: facility name, type, address changes
  Based on: stg_encounter (location_id, source_system)
*/

with source_facilities as (
    select distinct
        location_id as facility_id,
        source_system,
        'Facility ' || location_id as name,
        'hospital' as facility_type,
        null as address_line1,
        null as address_line2,
        null as city,
        null as state,
        null as postal_code,
        null as country,
        null as phone,
        null as network,
        null as license_number,
        md5(concat(location_id, '|', source_system)) as facility_hash,
        current_timestamp as created_at,
        current_timestamp as updated_at
    from {{ ref('stg_encounter') }}
    where location_id is not null
    {% if is_incremental() %}
    and current_timestamp >= (select coalesce(max(updated_at), cast('1970-01-01' as timestamp)) from {{ this }})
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
        sf.facility_id,
        sf.source_system,
        sf.facility_hash,
        sf.name,
        sf.facility_type,
        sf.address_line1,
        sf.address_line2,
        sf.city,
        sf.state,
        sf.postal_code,
        sf.country,
        sf.phone,
        sf.network,
        sf.license_number,
        sf.created_at,
        sf.updated_at,
        case
            when cd.facility_sk is null then 'NEW'
            when cd.name != sf.name
              or cd.facility_type != sf.facility_type
            then 'CHANGED'
            else 'UNCHANGED'
        end as change_type,
        cd.facility_sk as existing_sk
    from source_facilities sf
    left join current_dim cd
        on sf.facility_hash = cd.facility_hash
)

select
    coalesce(existing_sk, row_number() over (order by facility_id) + coalesce((select max(facility_sk) from {{ this }}), 0)) as facility_sk,
    facility_id,
    source_system,
    name,
    facility_type,
    address_line1,
    address_line2,
    city,
    state,
    postal_code,
    country,
    phone,
    network,
    license_number,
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
    facility_sk,
    facility_id,
    source_system,
    name,
    facility_type,
    address_line1,
    address_line2,
    city,
    state,
    postal_code,
    country,
    phone,
    network,
    license_number,
    valid_from,
    valid_to,
    is_current,
    created_at,
    updated_at
from current_dim
where facility_sk not in (select existing_sk from staged where change_type = 'CHANGED')

{% else %}
-- First run: insert all as current records
select
    row_number() over (order by facility_id) as facility_sk,
    facility_id,
    source_system,
    name,
    facility_type,
    address_line1,
    address_line2,
    city,
    state,
    postal_code,
    country,
    phone,
    network,
    license_number,
    created_at as valid_from,
    cast('9999-12-31 23:59:59' as timestamp) as valid_to,
    true as is_current,
    created_at,
    updated_at
from source_facilities
{% endif %}