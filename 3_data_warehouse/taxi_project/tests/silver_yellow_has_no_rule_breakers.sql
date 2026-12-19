SELECT *
FROM {{ ref('silver_yellow') }}
WHERE dropoff_ts <= pickup_ts
  OR trip_duration_min > {{ var('max_duration_min') }}
  OR trip_distance_mi > {{ var('max_distance_mi') }}
  OR fare_amount > {{ var('max_fare') }}
  OR pickup_ts < DATE '{{ var("period_start") }}'
  OR pickup_ts >= DATE '{{ var("period_end") }}'