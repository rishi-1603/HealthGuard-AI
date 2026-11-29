-- Grain tests for mart models
-- Each test should return 0 rows if grain is correct

-- mart_patient_summary: one row per patient
select 'mart_patient_summary' as model_name, patient_id as key_1, null as key_2, null as key_3, count(*) as cnt
from {{ ref('mart_patient_summary') }}
group by patient_id
having count(*) > 1

union all

-- mart_encounter_utilization: one row per service_date + encounter_class
select 'mart_encounter_utilization' as model_name, service_date as key_1, encounter_class as key_2, null as key_3, count(*) as cnt
from {{ ref('mart_encounter_utilization') }}
group by service_date, encounter_class
having count(*) > 1

union all

-- mart_observation_trends: one row per obs_date + code + unit
select 'mart_observation_trends' as model_name, obs_date as key_1, code as key_2, unit as key_3, count(*) as cnt
from {{ ref('mart_observation_trends') }}
group by obs_date, code, unit
having count(*) > 1