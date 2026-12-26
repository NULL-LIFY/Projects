SELECT *
FROM {{ ref('silver_fhvhv') }}
WHERE dropoff_ts <= pickup_ts
  OR trip_duration_min > {{ var('max_duration_min') }}
  OR (base_passenger_fare > {{ var('max_fare') }} AND trip_distance_mi < 20)
  OR pickup_ts < DATE '{{ var("period_start") }}'
  OR pickup_ts > DATE '{{ var("period_end") }}'