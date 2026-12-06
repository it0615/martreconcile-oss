select event_day, cast(sum(units) as numeric(38, 0)) as units, count(*) as active_keys
from {{ source('source_history', 'accepted_history') }}
where accepted_sequence <= {{ batch_boundary() }} and operation = 'upsert'
group by event_day
