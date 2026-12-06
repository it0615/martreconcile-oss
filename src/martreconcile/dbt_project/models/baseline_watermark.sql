{{ config(materialized='incremental', incremental_strategy='delete+insert', unique_key='event_day') }}
select event_day, units, active_keys
from {{ ref('baseline_delta') }}
