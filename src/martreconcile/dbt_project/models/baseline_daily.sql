{{ config(materialized='ephemeral') }}
with ranked as (
    select event_day, units, operation,
        row_number() over (partition by event_key order by revision desc) as version_rank
    from {{ source('source_history', 'accepted_history') }}
    where accepted_sequence <= {{ batch_boundary() }}
)
select event_day, cast(sum(units) as numeric(38, 0)) as units, count(*) as active_keys
from ranked
where version_rank = 1 and operation = 'upsert'
group by event_day
