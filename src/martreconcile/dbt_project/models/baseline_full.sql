select event_day, units, active_keys
from {{ ref('baseline_daily') }}
