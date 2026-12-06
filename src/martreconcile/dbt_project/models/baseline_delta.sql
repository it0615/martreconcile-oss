{{ config(materialized='view') }}
select event_day, units, active_keys
from {{ ref('baseline_daily') }}
where event_day >= cast('{{ var("watermark", "0001-01-01") }}' as date)
