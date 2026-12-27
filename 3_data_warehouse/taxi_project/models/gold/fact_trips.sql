-- Grain: one row per trip, all four taxi types.
-- Columns a type doesn't have become NULL (UNION ALL BY NAME).

WITH trips AS (
  SELECT
    'yellow' AS taxi_type,
    pickup_ts,
    dropoff_ts,
    pu_zone_id,
    do_zone_id,
    trip_duration_min,
    trip_distance_mi,
    fare_amount,
    tip_amount,
    total_amount,
    NULLIF(payment_type::INTEGER, 0) AS payment_type,
    is_payment_type_0 AS is_payment_type_missing,
    is_outlier_distance,
    is_outlier_fare,
    is_outlier_duration
  FROM {{ ref('silver_yellow') }}

  UNION ALL BY NAME

  SELECT
    'green' AS taxi_type,
    pickup_ts,
    dropoff_ts,
    pu_zone_id,
    do_zone_id,
    trip_duration_min,
    trip_distance_mi,
    fare_amount,
    tip_amount,
    total_amount,
    payment_type,
    is_payment_type_missing,
    is_outlier_distance,
    is_outlier_fare,
    is_outlier_duration
  FROM {{ ref('silver_green') }}

  UNION ALL BY NAME

  SELECT
    'fhvhv' AS taxi_type,
    pickup_ts,
    dropoff_ts,
    pu_zone_id,
    do_zone_id,
    trip_duration_min,
    trip_distance_mi,
    base_passenger_fare AS fare_amount,
    tips AS tip_amount,
    is_outlier_distance,
    is_outlier_fare,
    is_outlier_duration
  FROM {{ ref('silver_fhvhv') }}

  UNION ALL BY NAME

  SELECT
    'fhv' AS taxi_type,
    pickup_ts,
    dropoff_ts,
    pu_zone_id,
    do_zone_id,
    trip_duration_min,
    is_outlier_duration
  FROM {{ ref('silver_fhv') }}
)

SELECT
  *,
  pickup_ts::DATE AS pickup_date,
  date_trunc('hour', pickup_ts) AS pickup_hour_ny
FROM trips