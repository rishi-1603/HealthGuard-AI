{{ config(
    materialized='table',
    unique_key='date_sk'
) }}

/*
  dim_date - Date Dimension (Static, no SCD needed)
  
  Surrogate key: date_sk (YYYYMMDD integer)
  Covers: 2020-01-01 to 2035-12-31
  DuckDB compatible
*/

with date_spine as (
    {% set start_date = '2020-01-01' %}
    {% set end_date = '2035-12-31' %}
    
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('" ~ start_date ~ "' as date)",
        end_date="cast('" ~ end_date ~ "' as date)"
    ) }}
),

date_attributes as (
    select
        cast(date_day as date) as date_actual,
        cast(strftime(date_day, '%Y%m%d') as integer) as date_sk,
        extract(year from date_day) as year,
        extract(quarter from date_day) as quarter,
        extract(month from date_day) as month,
        strftime(date_day, '%B') as month_name,
        extract(day from date_day) as day_of_month,
        extract(dow from date_day) as day_of_week,
        strftime(date_day, '%A') as day_name,
        extract(doy from date_day) as day_of_year,
        extract(week from date_day) as week_of_year,
        extract(isodow from date_day) as iso_day_of_week,
        extract(year from date_day) as iso_year,
        case when extract(dow from date_day) in (0, 6) then true else false end as is_weekend,
        case when extract(month from date_day) = 1 and extract(day from date_day) = 1 then true else false end as is_new_year,
        case when extract(month from date_day) = 12 and extract(day from date_day) = 25 then true else false end as is_christmas,
        strftime(date_day, '%Y-%m') as year_month,
        concat(extract(year from date_day)::varchar, '-Q', extract(quarter from date_day)::varchar) as year_quarter,
        case
            when extract(month from date_day) >= 10 then extract(year from date_day) + 1
            else extract(year from date_day)
        end as fiscal_year,
        case
            when extract(month from date_day) >= 10 then extract(month from date_day) - 9
            else extract(month from date_day) + 3
        end as fiscal_month
    from date_spine
)

select
    date_sk,
    date_actual,
    year,
    quarter,
    month,
    month_name,
    day_of_month,
    day_of_week,
    day_name,
    day_of_year,
    week_of_year,
    iso_day_of_week,
    extract(week from date_actual) as iso_week,
    iso_year,
    is_weekend,
    is_new_year,
    is_christmas,
    year_month,
    year_quarter,
    fiscal_year,
    fiscal_month,
    current_timestamp as created_at
from date_attributes
order by date_sk