with latest as (
    select distinct on (event_key) event_key, operation, event_day, units
    from {{ source('source_history', 'accepted_history') }}
    where accepted_sequence <= {{ batch_boundary() }}
    order by event_key, revision desc
)
select l.event_day, cast(sum(l.units) as numeric(38, 0)) as units, count(*) as active_keys
from latest l
join {{ ref('affected_days') }} d using (event_day)
where l.operation = 'upsert'
group by l.event_day
