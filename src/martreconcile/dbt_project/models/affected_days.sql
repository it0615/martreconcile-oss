with changed_keys as (
    select distinct event_key
    from {{ source('source_history', 'accepted_history') }}
    where accepted_sequence = {{ batch_boundary() }}
),
previous as (
    select distinct on (h.event_key)
        h.event_key, h.revision, h.operation, h.event_day
    from {{ source('source_history', 'accepted_history') }} h
    join changed_keys k using (event_key)
    where h.accepted_sequence < {{ batch_boundary() }}
    order by h.event_key, h.revision desc
),
current_revision as (
    select distinct on (h.event_key)
        h.event_key, h.revision, h.operation, h.event_day
    from {{ source('source_history', 'accepted_history') }} h
    join changed_keys k using (event_key)
    where h.accepted_sequence <= {{ batch_boundary() }}
    order by h.event_key, h.revision desc
)
select previous.event_day
from current_revision c left join previous using (event_key)
where c.revision is distinct from previous.revision and previous.operation = 'upsert'
union
select c.event_day
from current_revision c left join previous using (event_key)
where c.revision is distinct from previous.revision and c.operation = 'upsert'
