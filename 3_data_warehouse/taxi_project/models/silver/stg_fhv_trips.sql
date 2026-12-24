{{ config(materialized = 'view') }}

WITH base AS (
  SELECT
    dispatching_base_num,
    Affiliated_base_number AS affiliated_base_num,
    pickup_datetime AS pickup_ts,
    dropOff_datetime AS dropoff_ts,
    PUlocationID::INTEGER AS pu_zone_id,
    DOlocationID::INTEGER AS do_zone_id,
    _source_file,
    DATEDIFF('second', pickup_datetime, dropOff_datetime) / 60.0 AS trip_duration_min,
    -- numbers identical rows within the same file: 1 = the copy we keep
    ROW_NUMBER() OVER (
      PARTITION BY dispatching_base_num, Affiliated_base_number, pickup_datetime,
        dropOff_datetime, PUlocationID, DOlocationID, SR_Flag, _source_file
    ) AS copy_number
FROM {{ source('bronze', 'bronze_fhv') }}
)
SELECT
  * EXCLUDE (copy_number),
  CASE
    WHEN pickup_ts < DATE '{{ var("period_start") }}'
      OR pickup_ts >= DATE '{{ var("period_end") }}' THEN 'pickup_outside_period'
    WHEN dropoff_ts < pickup_ts THEN 'dropoff_before_pickup'
    WHEN dropoff_ts = pickup_ts THEN 'zero_duration'
    WHEN trip_duration_min > {{ var('max_duration_min') }} THEN 'duration_over_cap'
    -- fhv has few columns, so identical rows are assumed to be duplicates
    WHEN copy_number > 1 THEN 'duplicate_row'
  END AS reject_reason,
  pu_zone_id IS NULL AS is_pu_zone_missing,
  do_zone_id IS NULL AS is_do_zone_missing,
FROM base