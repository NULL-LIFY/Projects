{{ config(materialized = 'view') }}

WITH base AS (
  SELECT
    hvfhs_license_num,
    dispatching_base_num,
    originating_base_num,
    request_datetime AS request_ts,
    on_scene_datetime AS on_scene_ts,
    pickup_datetime AS pickup_ts,
    dropoff_datetime AS dropoff_ts,
    PULocationID AS pu_zone_id,
    DOLocationID AS do_zone_id,
    trip_miles AS trip_distance_mi,
    -- reported by the company: differs from the timestamps on some rows
    trip_time AS trip_time_s,
    base_passenger_fare,
    tolls,
    bcf,
    sales_tax,
    congestion_surcharge,
    airport_fee,
    tips,
    driver_pay,
    cbd_congestion_fee,
    shared_request_flag,
    shared_match_flag,
    access_a_ride_flag,
    wav_request_flag,
    wav_match_flag,
    _source_file,
    DATEDIFF('second', pickup_datetime, dropoff_datetime) / 60.0 AS trip_duration_min
  FROM {{ source('bronze', 'bronze_fhvhv') }}
)
SELECT
  *,
  CASE
    WHEN pickup_ts < DATE '{{ var("period_start") }}'
      OR pickup_ts >= DATE '{{ var("period_end") }}' THEN 'pickup_outside_period'
    WHEN dropoff_ts < pickup_ts THEN 'dropoff_before_pickup'
    WHEN dropoff_ts = pickup_ts THEN 'zero_duration'
    WHEN trip_duration_min > {{ var('max_duration_min') }} THEN 'duration_over_cap'
    -- long trips can cost over the cap legitimately, so only short ones are rejected
    WHEN base_passenger_fare > {{ var('max_fare') }}
      AND trip_distance_mi < 20 THEN 'fare_over_cap'
  END AS reject_reason,
  -- coalesce turns a NULL comparison into false to every flag is true or false
  COALESCE(base_passenger_fare <= 0, FALSE) AS is_nonpositive_fare,
  COALESCE(trip_distance_mi <= 0, FALSE) AS is_zero_distance,
  COALESCE(request_ts > pickup_ts, FALSE) AS is_request_after_pickup,
  COALESCE(on_scene_ts > pickup_ts, FALSE) AS is_on_scene_after_pickup
FROM base