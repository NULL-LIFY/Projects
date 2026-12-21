{{ config(materialized = 'view') }}

WITH base AS (
  SELECT
    VendorID::INTEGER AS vendorid,
    lpep_pickup_datetime AS pickup_ts,
    lpep_dropoff_datetime AS dropoff_ts,
    passenger_count::INTEGER AS passenger_count,
    trip_distance AS trip_distance_mi,
    RatecodeID::INTEGER AS rate_code_id,
    store_and_fwd_flag,
    PULocationID AS pu_zone_id,
    DOLocationID AS do_zone_id,
    payment_type::INTEGER AS payment_type,
    trip_type::INTEGER AS trip_type,
    fare_amount,
    extra,
    mta_tax,
    tip_amount,
    tolls_amount,
    improvement_surcharge,
    congestion_surcharge,
    cbd_congestion_fee,
    total_amount,
    _source_file,
    DATEDIFF('second', lpep_pickup_datetime, lpep_dropoff_datetime) / 60.0 AS trip_duration_min
  FROM {{ source('bronze', 'bronze_green') }}
)
SELECT
  *,
  CASE
    WHEN pickup_ts < DATE '{{ var("period_start") }}'
      OR pickup_ts >= DATE '{{ var("period_end") }}' THEN
      'pickup_outside_period'
    WHEN dropoff_ts < pickup_ts THEN 'dropoff_before_pickup'
    WHEN dropoff_ts = pickup_ts THEN 'zero_duration'
    WHEN trip_duration_min > {{ var('max_duration_min') }} THEN 'duration_over_cap'
    WHEN trip_distance_mi > {{ var('max_distance_mi') }} THEN 'distance_over_cap'
    WHEN fare_amount > {{ var('max_fare') }} THEN 'fare_over_cap'
    -- types 3 and 4, and a missing type, can have a zero or negative fare
    -- for legitimate reasons, so they stay as flags
    WHEN fare_amount <= 0 AND payment_type IN (1, 2, 5) THEN 'non_positive_fare_type_1_2_5'
  END AS reject_reason,
  -- green stores the missing payment type as NULL (yellow uses 0)
  payment_type IS NULL AS is_payment_type_missing,
  -- coalesce turns a NULL comparison into false so every flag is true and false
  COALESCE(passenger_count = 0, FALSE) AS is_zero_passengers,
  COALESCE(trip_distance_mi <= 0, FALSE) AS is_zero_distance,
  COALESCE(fare_amount <= 0, FALSE) AS is_nonpositive_fare
FROM base