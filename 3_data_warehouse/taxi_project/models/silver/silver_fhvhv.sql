-- Good rows, plus outlier flags based on the 99.9th percentile of good rows
WITH good AS (
  SELECT * EXCLUDE (reject_reason)
  FROM {{ ref('stg_fhvhv_trips') }}
  WHERE reject_reason IS NULL
),
thresholds AS (
  SELECT
    quantile_cont(trip_distance_mi, 0.999) AS p_dist,
    quantile_cont(base_passenger_fare, 0.999) AS p_fare,
    quantile_cont(trip_duration_min, 0.999) AS p_dur
  FROM good
)
SELECT
  good.*,
  COALESCE(trip_distance_mi > p_dist, FALSE) AS is_outlier_distance,
  COALESCE(base_passenger_fare > p_fare, FALSE) AS is_outlier_fare,
  COALESCE(trip_duration_min > p_dur, FALSE) AS is_outlier_duration
FROM good
CROSS JOIN thresholds 