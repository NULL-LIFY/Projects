SELECT *
FROM {{ ref('silver_fhv') }}
WHERE dropoff_ts <= pickup_ts
  OR trip_duration_min > {{ var('max_duration_min') }}
  OR pickup_ts < DATE '{{ var("period_start") }}'
  OR pickup_ts >= DATE '{{ var("period_end") }}'
  